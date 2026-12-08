import re
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="INVARIA_", extra="ignore")
    database_url: str = "sqlite:///./.data/invaria.db"
    data_dir: Path = Path(".data")
    fixture_dir: Path = ROOT / "fixtures"
    ollama_url: str = "http://127.0.0.1:11434"
    reasoning_model: str = "gemma4:e4b"
    embedding_model: str = "embeddinggemma"
    model_timeout: int = 180
    model_job_timeout: int = 360
    semgrep_enabled: bool = True
    max_files: int = 2000
    max_file_bytes: int = 500_000
    max_total_bytes: int = 20_000_000
    max_repo_bytes: int = 100_000_000
    max_documents: int = 10
    max_document_bytes: int = 8_000_000
    max_document_total_bytes: int = 25_000_000
    max_document_characters: int = 750_000
    document_timeout: int = 45
    max_request_bytes: int = 38_000_000
    max_packet_tracer_bytes: int = 10_000_000
    max_json_bytes: int = 64 * 1024
    request_body_timeout: int = 60
    deployment: Literal["local", "production"] = "local"
    api_token: str = ""
    allowed_hosts: list[str] = ["localhost", "127.0.0.1", "testserver", "api"]
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]

    def validate_deployment(self):
        if self.deployment == "production":
            if not re.fullmatch(r"[A-Za-z0-9_-]{32,}", self.api_token):
                raise RuntimeError("Production requires an INVARIA_API_TOKEN of at least 32 URL-safe characters.")
            if make_url(self.database_url).get_backend_name() != "postgresql":
                raise RuntimeError("Production requires PostgreSQL.")
            if not self.allowed_hosts or any("*" in host for host in self.allowed_hosts):
                raise RuntimeError("Production requires an explicit INVARIA_ALLOWED_HOSTS list.")
            if "*" in self.cors_origins:
                raise RuntimeError("Production requires explicit INVARIA_CORS_ORIGINS.")
            if self.semgrep_enabled:
                raise RuntimeError("Set INVARIA_SEMGREP_ENABLED=false in production until its dependency advisories are resolved.")


settings = Settings()
