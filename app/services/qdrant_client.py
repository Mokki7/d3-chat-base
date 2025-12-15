from qdrant_client import QdrantClient
from app.core.config import settings

_q = None
_last = None

def qdrant():
    global _q, _last

    qdrant_url = settings.QDRANT_URL
    timeout = 30.0

    grpc_options = {
        "grpc.keepalive_time_ms": 20000,
        "grpc.keepalive_timeout_ms": 10000,
        "grpc.keepalive_permit_without_calls": 1,
        "grpc.http2.max_pings_without_data": 0,
        "grpc.max_receive_message_length": 64 * 1024 * 1024,
        "grpc.max_send_message_length": 64 * 1024 * 1024,
    }

    cfg = (qdrant_url, timeout, tuple(sorted(grpc_options.items())))
    
    if _q is None or _last != cfg:
        _q = QdrantClient(
            url=qdrant_url,
            prefer_grpc=True,
            timeout=timeout,
            grpc_options=grpc_options,
        )
        _last = cfg

    return _q

# _q = None

# def qdrant():
#     global _q
#     if _q is None:
#         _q = QdrantClient(
#             url=settings.QDRANT_URL,    
#             api_key=(settings.QDRANT_API_KEY or None),
#             prefer_grpc=False,
#             timeout=30.0,
#         )
#     return _q
