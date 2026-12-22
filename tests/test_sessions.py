from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.sessions import SessionStore


class SessionStoreTests(unittest.TestCase):
    def test_create_read_and_delete(self):
        with tempfile.TemporaryDirectory() as directory, patch("app.sessions.settings") as settings:
            settings.data_dir = Path(directory)
            settings.session_ttl_minutes = 60
            store = SessionStore()
            session = store.create("bill.pdf", b"%PDF-content")
            self.assertEqual(session.read_pdf(), b"%PDF-content")
            self.assertIsNotNone(store.get(session.id))
            self.assertTrue(store.delete(session.id))
            self.assertFalse(session.pdf_path.exists())
            self.assertIsNone(store.get(session.id))


if __name__ == "__main__":
    unittest.main()
