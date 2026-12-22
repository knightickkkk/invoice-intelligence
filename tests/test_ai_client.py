from __future__ import annotations

import base64
import json
import unittest
from unittest.mock import patch

from app.ai_client import ANALYSIS_TOOL_NAME, AIServiceError, analyze_invoice, ask_about_invoice
from app.schemas import AnalysisResult


class FakeResponse:
    def __init__(self, body: dict):
        self.body = json.dumps(body).encode()
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return self.body


class AIClientTests(unittest.TestCase):
    def setUp(self):
        self.analysis = {
            "summary": "Invoice for office supplies.",
            "extracted_fields": [{
                "name": "Invoice number", "value": "INV-100", "confidence": 0.98,
                "page": 1, "evidence": "Invoice No: INV-100", "note": "",
            }],
            "line_items": [], "warnings": [], "totals_check": "Printed total is present.",
        }

    @patch("app.ai_client.settings")
    @patch("app.ai_client.urllib.request.urlopen")
    def test_analysis_sends_pdf_and_returns_validated_tool_data(self, mock_urlopen, mock_settings):
        mock_settings.model_ready = True
        mock_settings.api_url = "https://model.invalid/v1/messages"
        mock_settings.api_key = "fake-secret"
        mock_settings.model = "claude-test"
        mock_settings.timeout_seconds = 2
        mock_urlopen.return_value = FakeResponse({"content": [{
            "type": "tool_use", "name": ANALYSIS_TOOL_NAME, "input": self.analysis,
        }]})
        result = analyze_invoice(b"%PDF-fake", "invoice.pdf", ["Invoice number"])
        self.assertIsInstance(result, AnalysisResult)
        self.assertEqual(result.extracted_fields[0].value, "INV-100")
        request = mock_urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.get_header("Authorization"), "Bearer fake-secret")
        document = payload["messages"][0]["content"][0]
        self.assertEqual(base64.b64decode(document["source"]["data"]), b"%PDF-fake")
        self.assertEqual(payload["tool_choice"]["name"], ANALYSIS_TOOL_NAME)

    @patch("app.ai_client.settings")
    @patch("app.ai_client.urllib.request.urlopen")
    def test_missing_requested_field_is_returned_as_null(self, mock_urlopen, mock_settings):
        mock_settings.model_ready = True
        mock_settings.api_url = "https://model.invalid/v1/messages"
        mock_settings.api_key = "fake-secret"
        mock_settings.model = "claude-test"
        mock_settings.timeout_seconds = 2
        mock_urlopen.return_value = FakeResponse({"content": [{
            "type": "tool_use", "name": ANALYSIS_TOOL_NAME, "input": self.analysis,
        }]})
        result = analyze_invoice(b"%PDF-fake", "invoice.pdf", ["Invoice number", "GSTIN"])
        self.assertEqual([item.name for item in result.extracted_fields], ["Invoice number", "GSTIN"])
        self.assertIsNone(result.extracted_fields[1].value)
        self.assertEqual(result.extracted_fields[1].confidence, 0)

    @patch("app.ai_client.settings")
    @patch("app.ai_client.urllib.request.urlopen")
    def test_chat_returns_model_text(self, mock_urlopen, mock_settings):
        mock_settings.model_ready = True
        mock_settings.api_url = "https://model.invalid/v1/messages"
        mock_settings.api_key = "fake-secret"
        mock_settings.model = "claude-test"
        mock_settings.timeout_seconds = 2
        mock_urlopen.return_value = FakeResponse({"content": [{"type": "text", "text": "Payment is due on 2026-12-31."}]})
        answer = ask_about_invoice(b"%PDF-fake", [], "When is payment due?")
        self.assertEqual(answer, "Payment is due on 2026-12-31.")

    @patch("app.ai_client.settings")
    def test_missing_configuration_fails_closed(self, mock_settings):
        mock_settings.model_ready = False
        with self.assertRaises(AIServiceError):
            analyze_invoice(b"%PDF-fake", "invoice.pdf", ["Invoice number"])


if __name__ == "__main__":
    unittest.main()
