import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass


class Settings:
    def __init__(self):
        self.DATABASE_URL = self._req("DATABASE_URL")
        self.CORS_ORIGINS = self._req("CORS_ORIGINS")

        self.JWT_SECRET = self._req("JWT_SECRET")
        self.JWT_ALG = self._req("JWT_ALG")
        self.ACCESS_TOKEN_EXPIRE_MINUTES = self._as_int(self._req("ACCESS_TOKEN_EXPIRE_MINUTES"), "ACCESS_TOKEN_EXPIRE_MINUTES")

        self.CHAT_DEBUG = self._as_bool(os.getenv("CHAT_DEBUG"))
        self.RAG_COLLECTION = os.getenv("RAG_COLLECTION")

        self.RAG_EMBEDDING_MODEL = self._req("RAG_EMBEDDING_MODEL")
        self.RERANK_EMBEDDING_MODEL = self._req("RERANK_EMBEDDING_MODEL")
        self.RERANK_MAX_LEN = int(getattr(self, "RERANK_MAX_LEN", 256) or 256)

        self.LITE_LLM_BASE_URL = self._req("LITE_LLM_BASE_URL")
        self.LITE_LLM_API_KEY_DEVELOPMENT = self._req("LITE_LLM_API_KEY_DEVELOPMENT")
        self.LITE_LLM_DEFAULT_MODEL = self._req("LITE_LLM_DEFAULT_MODEL")

        self.QDRANT_URL = self._req("QDRANT_URL")
        self.QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

        self.CODE_ROUTER_CENTROIDS = self._req("CODE_ROUTER_CENTROIDS")

        self.USE_REMOTE_EMBEDDINGS = self._as_bool(os.getenv("USE_REMOTE_EMBEDDINGS"))
        self.REMOTE_EMBED_BASE_URL = os.getenv("REMOTE_EMBED_BASE_URL")
        self.REMOTE_EMBED_MODEL = os.getenv("REMOTE_EMBED_MODEL")
        self.REMOTE_EMBED_API_KEY = os.getenv("REMOTE_EMBED_API_KEY") or self.LITE_LLM_API_KEY_DEVELOPMENT

        self.USE_REMOTE_RERANK = self._as_bool(os.getenv("USE_REMOTE_RERANK"))
        self.RERANK_REMOTE_BASE_URL = os.getenv("RERANK_REMOTE_BASE_URL")
        self.RERANK_REMOTE_MODEL = os.getenv("RERANK_REMOTE_MODEL")
        self.RERANK_REMOTE_API_KEY = os.getenv("RERANK_REMOTE_API_KEY")

        self.LDAP_SERVER = os.getenv("LDAP_SERVER")
        self.LDAP_PORT = self._as_int_or_none(os.getenv("LDAP_PORT"), "LDAP_PORT")
        self.LDAP_ADMIN_USER = os.getenv("LDAP_ADMIN_USER")
        self.LDAP_ADMIN_PASSWORD = os.getenv("LDAP_ADMIN_PASSWORD")
        self.LDAP_BASE_DN = os.getenv("LDAP_BASE_DN")
        self.LDAP_DOMAIN_KMG = os.getenv("LDAP_DOMAIN_KMG")
        self.LDAP_BASE_DN_KMG = os.getenv("LDAP_BASE_DN_KMG")
        self.LDAP_DOMAIN_KMKL = os.getenv("LDAP_DOMAIN_KMKL")
        self.LDAP_BASE_DN_KMKL = os.getenv("LDAP_BASE_DN_KMKL")

        self._validate_modes()


    def _req(self, name):
        v = os.getenv(name)
        if v is None or str(v).strip() == "":
            raise ValueError(f"env `{name}` is required")
        return v

    def _as_bool(self, v):
        s = (str(v or "")).strip().lower()
        return s in ("1", "true", "yes", "on")

    def _as_int(self, v, name):
        try:
            return int(str(v).strip())
        except Exception:
            raise ValueError(f"env `{name}` must be integer")

    def _as_int_or_none(self, v, name):
        if v is None or str(v).strip() == "":
            return None
        return self._as_int(v, name)

    def _validate_modes(self):
        if self.USE_REMOTE_EMBEDDINGS:
            if not self.REMOTE_EMBED_BASE_URL or not self.REMOTE_EMBED_MODEL:
                raise ValueError("Remote embeddings enabled: set `REMOTE_EMBED_BASE_URL` and `REMOTE_EMBED_MODEL`")
            if not self.REMOTE_EMBED_API_KEY or str(self.REMOTE_EMBED_API_KEY).strip() == "":
                raise ValueError("Remote embeddings: set `REMOTE_EMBED_API_KEY` or `LITE_LLM_API_KEY_DEVELOPMENT`")
        if self.USE_REMOTE_RERANK:
            if not self.RERANK_REMOTE_BASE_URL or not self.RERANK_REMOTE_MODEL:
                raise ValueError("Remote rerank enabled: set `RERANK_REMOTE_BASE_URL` and `RERANK_REMOTE_MODEL`")
        mode_emb = "remote" if self.USE_REMOTE_EMBEDDINGS else "local"
        mode_rr = "remote" if self.USE_REMOTE_RERANK else "local"
        print(f"[cfg] embeddings={mode_emb}, rerank={mode_rr}")


settings = Settings()
