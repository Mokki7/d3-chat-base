from __future__ import annotations
import uuid
from typing import Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.logging import get_logger, init_logging
from app.db.session import get_session
from app.models.chat import Chat
from app.utils.debug_trace import DebugTrace
from app.tools import events, auth, chats, classify, routing, agent, stream, post
from app.services.history import build_dialog_tail_for_router

init_logging()
log = get_logger("app.api.v1.ws")
router = APIRouter()

@router.websocket("/ws/stream")
async def ws_stream(ws: WebSocket, session: AsyncSession = Depends(get_session)):
    await ws.accept()

    #Аутентификация и сессия
    token = ws.query_params.get("token")
    user, is_admin = await auth.resolve_user_from_token(session, token)
    chat_id = ws.query_params.get("chat_id")
    raw_model = ws.query_params.get("model", "instruct")
    model = raw_model if raw_model in {"instruct", "think"} else "instruct"
    chat: Optional[Chat] = await chats.get_chat(session, chat_id, getattr(user, "id", None))
    prev_intent, prev_answer = None, None

    while True:
        try:
            question = await ws.receive_text()
        except WebSocketDisconnect:
            log.info("client disconnected"); return

        turn_id = str(uuid.uuid4())
        debug_enabled = settings.CHAT_DEBUG or (ws.query_params.get("debug") in {"1","true","yes"})
        dbg = DebugTrace(turn_id, enabled=debug_enabled, emit_ws=lambda p: events.send(ws, events.make_event("debug", turn_id, p)))

        #Сохранение входящего сообщения
        mid = await chats.save_incoming(session, chat, getattr(user, "id", None), question)

        #Классификация запроса
        router_tail = await build_dialog_tail_for_router(session=session, chat_id=getattr(chat, "id", None), current_question=question, n=5)
        intent = await classify.classify(question, prev_intent=prev_intent, prev_answer=prev_answer, dialog_tail=router_tail)
        await events.send(ws, events.make_event("intent", turn_id, intent))


        #Обработка по типу интента
        if classify.is_quick_reply(intent):
            msg = classify.quick_reply_text(intent)
            await events.send(ws, events.make_event("start", turn_id, {"question": question, "collection": "router"}))
            await events.send(ws, events.make_event("end", turn_id, {"final_text": msg}))
            await chats.save_outgoing(session, chat, msg, collection=None, sources=[], model=model)
            prev_answer = msg
            prev_intent = {"type": ((intent or {}).get("type") or "").upper()}
            continue

        #Определение роли и коллекции, инференс кодов
        role_name, collection_name = await routing.resolve_role_collection(session, user)
        
        await events.send(ws, events.make_event("start", turn_id, {
            "question": question, "collection": collection_name, "model": model, "codes": []
        }))

        #Поиск релевантных документов RAG
        from app.services.search.pipeline import handle_query
        res = handle_query(collection_name, intent, question, role_name=role_name, topk=10, ctx_limit=5)

        if not res["hits"]:
            final_text = "Извините, я не смог найти информацию по вашему запросу."
            await events.send(ws, events.make_event("end", turn_id, {"final_text": final_text}))
            await chats.save_outgoing(session, chat, final_text, collection=collection_name, sources=[], model=model)
            continue

        #История + Стриминг ответа
        msgs = await agent.build_messages(
            session=session, role_name=role_name, model=model,
            chat_id=getattr(chat, "id", None), rag_ctx=res["context"], rag_struct=res.get("hits_struct"), user_question=question, n_last=5,
        )

        pieces = []; streamed = False
        async for piece in stream.stream_instruct(msgs):
            pieces.append(piece)
            await events.send(ws, events.make_event("token", turn_id, {"text": piece}))
            streamed = True

        final = "".join(pieces).replace("\r\n", "\n")
        final = post.clean_embedded_sources(final)
        final_with_sources = post.attach_sources(final, res["sources"])

        await events.send(ws, events.make_event("sources", turn_id, {"sources": res["sources"]}))
        await events.send(ws, events.make_event("end", turn_id, {"final_text": final_with_sources, "streamed": streamed, "model": model}))
        await chats.save_outgoing(session, chat, final_with_sources, collection=collection_name, sources=res["sources"], model=model)
        prev_answer, prev_intent = final, {"type": "LEGAL_QUERY"}
