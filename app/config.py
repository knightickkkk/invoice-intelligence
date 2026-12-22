from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    api_url: str = os.getenv("CLAUDE_API_URL", "").strip()
    api_key: str = os.getenv("CLAUDE_API_KEY", "").strip()
    model: str = os.getenv("CLAUDE_MODEL", "").strip()
    timeout_seconds: float = float(os.getenv("CLAUDE_TIMEOUT_SECONDS", "120"))
    username: str = os.getenv("APP_USERNAME", "").strip()
    password: str = os.getenv("APP_PASSWORD", "")
    data_dir: Path = Path(os.getenv("INVOICE_DATA_DIR", "./data/private")).expanduser()
    session_ttl_minutes: int = int(os.getenv("INVOICE_SESSION_TTL_MINUTES", "60"))
    max_upload_mb: int = int(os.getenv("INVOICE_MAX_UPLOAD_MB", "15"))

    @property
    def model_ready(self) -> bool:
        return bool(self.api_url and self.api_key and self.model)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()
