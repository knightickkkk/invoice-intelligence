from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
import threading
import uuid

from app.config import settings


@dataclass
class DocumentSession:
    id: str
    filename: str
    pdf_path: Path
    created_at: datetime
    updated_at: datetime
    analysis: dict | None = None
    history: list[dict[str, str]] = field(default_factory=list)

    def read_pdf(self) -> bytes:
        return self.pdf_path.read_bytes()


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, DocumentSession] = {}
        self._lock = threading.RLock()
        self._root = settings.data_dir.resolve()
        self._root.mkdir(parents=True, exist_ok=True)
        # Sessions are intentionally in-memory only; remove files orphaned by a
        # previous process that terminated before its shutdown cleanup ran.
        for stale_file in self._root.glob("*.pdf"):
            stale_file.unlink(missing_ok=True)

    def _purge_expired_locked(self) -> None:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=settings.session_ttl_minutes)
        expired = [key for key, value in self._sessions.items() if value.updated_at < cutoff]
        for key in expired:
            self._delete_locked(key)

    def create(self, filename: str, pdf_bytes: bytes) -> DocumentSession:
        with self._lock:
            self._purge_expired_locked()
            if len(self._sessions) >= 100:
                raise RuntimeError("The document workspace is full. Delete an old session and try again.")
            session_id = uuid.uuid4().hex
            path = self._root / f"{session_id}.pdf"
            path.write_bytes(pdf_bytes)
            now = datetime.now(timezone.utc)
            session = DocumentSession(session_id, filename, path, now, now)
            self._sessions[session_id] = session
            return session

    def get(self, session_id: str) -> DocumentSession | None:
        with self._lock:
            self._purge_expired_locked()
            session = self._sessions.get(session_id)
            if session:
                session.updated_at = datetime.now(timezone.utc)
            return session

    def delete(self, session_id: str) -> bool:
        with self._lock:
            return self._delete_locked(session_id)

    def _delete_locked(self, session_id: str) -> bool:
        session = self._sessions.pop(session_id, None)
        if not session:
            return False
        session.pdf_path.unlink(missing_ok=True)
        return True

    def close(self) -> None:
        with self._lock:
            for key in list(self._sessions):
                self._delete_locked(key)


store = SessionStore()
