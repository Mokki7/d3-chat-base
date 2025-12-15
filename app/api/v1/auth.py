from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.session import get_session
from app.models.role import Role
from app.models.user import User
from app.core.security import hash_password, verify_password, create_access_token
from app.schemas.auth import RegisterIn, LoginIn, TokenOut

from app.services.ldap import ldap_auth, upsert_user_from_ldap, LdapNotFound, LdapBindError, LdapAuthError
from app.services.ldap.exceptions import LdapConnectError
from app.repositories.roles import get_default_role_id, get_role_name

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenOut)
async def register(body: RegisterIn, session: AsyncSession = Depends(get_session)):
    email = (body.email or "").strip().lower()
    exists = await session.execute(select(User).where(User.email == email))
    if exists.scalars().first():
        raise HTTPException(400, "Email уже зарегистрирован")
    
    default_role_id = await get_default_role_id(session)

    user = User(email=body.email,
                hashed_password=hash_password(body.password),
                full_name=body.full_name or "",
                role_id=default_role_id,
                is_active=True,
                auth_provider="local"
            )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    role_name = await get_role_name(session, user) or "user"
    return TokenOut(access_token=create_access_token(user.id, role=role_name))

@router.post("/login", response_model=TokenOut)
async def login(body: LoginIn, session: AsyncSession = Depends(get_session)):
    email = (body.email or "").strip().lower()
    password = body.password or ""

    q = await session.execute(select(User).where(User.email == email))
    user = q.scalars().first()

    if user and user.auth_provider == "local":
        if not user.hashed_password or not verify_password(password, user.hashed_password):
            raise HTTPException(401, "Неверный email или пароль")
        role_name = await get_role_name(session, user) or "user"
        return TokenOut(access_token=create_access_token(user.id, role=role_name))
    try:
        attrs = await ldap_auth(email, password)
        user = await upsert_user_from_ldap(session, attrs)
        role_name = await get_role_name(session, user)
        return TokenOut(access_token=create_access_token(user.id, role=role_name))

    except LdapNotFound:
        q = await session.execute(select(User).where(User.email == email))
        user = q.scalars().first()
        if not user or user.auth_provider != "local" or not user.hashed_password:
            raise HTTPException(401, "Неверный email или пароль")
        if not verify_password(password, user.hashed_password):
            raise HTTPException(401, "Неверный email или пароль")
        role_name = await get_role_name(session, user)
        return TokenOut(access_token=create_access_token(user.id, role=role_name))
    except LdapBindError:
        raise HTTPException(401, "Неверный email или пароль")
    except (LdapAuthError, LdapConnectError):
        raise HTTPException(502, "LDAP временно недоступен")

