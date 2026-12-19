from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "postgresql+psycopg://kw:kw-local-dev@localhost:5432/kw")
    profile: str = os.getenv("KW_PROFILE", "local")
    provider: str = os.getenv("KW_PROVIDER", "simulator")
    model_url: str = os.getenv("KW_MODEL_URL", "http://127.0.0.1:8080")
    embed_dir: str = os.getenv("KW_EMBED_MODEL_DIR", "./models/embedding")
    embed_revision: str = os.getenv("KW_EMBED_REVISION", "")
    generator_sha: str = os.getenv("KW_GENERATOR_SHA256", "")
    origin: str = os.getenv("KW_ORIGIN", "http://localhost:5173")
    session_secret: str = os.getenv("KW_SESSION_SECRET", "")
    local_password: str = os.getenv("KW_LOCAL_PASSWORD", "")
    oauth_client_id: str = os.getenv("KW_OAUTH_CLIENT_ID", "")
    oauth_client_secret: str = os.getenv("KW_OAUTH_CLIENT_SECRET", "")
    credential_key: str = os.getenv("KW_CREDENTIAL_KEY", "")
    def validate(self):
        if self.profile not in {"local", "test", "production"}:
            raise ValueError("unknown profile")
        if self.profile == "production":
            if self.provider != "drive" or len(self.session_secret) < 32:
                raise ValueError("production requires Drive and secret")
            if not self.origin.startswith("https://") or self.origin.endswith("/") or not self.oauth_client_id or not self.oauth_client_secret:
                raise ValueError("production requires HTTPS origin and configured OAuth client")
            from cryptography.fernet import Fernet
            Fernet(self.credential_key.encode())
        elif self.provider != "simulator":
            raise ValueError("local and test profiles permit simulator only")
        if len(self.session_secret) < 32:
            raise ValueError("KW_SESSION_SECRET must have at least 32 characters")
settings = Settings()
