# Invoice Intelligence

An AI-only workspace for understanding invoices. Upload a PDF, request any fields you need, inspect evidence-backed extraction results, and ask follow-up questions about the document.

There is no local text-extraction or Ghostscript fallback. The complete PDF is sent from the server to the configured Claude-compatible model endpoint. This supports selectable-text PDFs and scanned/image-based PDFs, subject to the model endpoint's document limits.

## What it does

- **Flexible extraction:** specify fields such as vendor GSTIN, invoice number, PO number, due date, tax breakdown, payment terms, and line items. Add natural-language instructions for unusual documents.
- **Evidence-backed results:** each returned field includes the model's confidence estimate, page (when identifiable), and a short supporting excerpt.
- **Invoice Q&A:** ask questions about the uploaded invoice without re-uploading it. Conversation context is held with the document session.
- **Validation hints:** the model reports arithmetic inconsistencies, missing information, and other items worth reviewing.
- **Export:** download the structured result as JSON or CSV.
- **Private-by-default setup:** API credentials stay in server environment variables. They are never sent to the browser.

> Confidence is a model estimate, not a calibrated probability. Always verify material amounts and payment details against the source document.

## Requirements

- Python 3.11 or later
- A Claude model endpoint that accepts the Claude Messages API format, PDF document blocks, and tool use
- A server-side API key for that endpoint

## Local setup

```bash
git clone https://github.com/knightickkkk/invoice-intelligence.git
cd invoice-intelligence
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
Copy-Item .env.example .env  # PowerShell
# cp .env.example .env      # macOS / Linux
```

Edit `.env` and set:

| Variable | Purpose |
|---|---|
| `CLAUDE_API_URL` | Full URL of the Claude Messages-compatible endpoint (ending in `/v1/messages` or equivalent) |
| `CLAUDE_API_KEY` | Server-side bearer token |
| `CLAUDE_MODEL` | Model identifier accepted by the configured endpoint |
| `CLAUDE_TIMEOUT_SECONDS` | Request timeout; defaults to 120 seconds |
| `APP_USERNAME` / `APP_PASSWORD` | HTTP Basic Auth credentials for the workspace |
| `INVOICE_DATA_DIR` | Temporary server-side storage for uploaded PDFs |
| `INVOICE_SESSION_TTL_MINUTES` | How long document sessions are retained; defaults to 60 minutes |
| `INVOICE_MAX_UPLOAD_MB` | Maximum PDF upload size; defaults to 15 MiB |

The API URL, key, and model are intentionally configured only on the server. Do not put them in JavaScript, HTML, frontend build variables, screenshots, or committed files. `.env` is ignored by Git.

Run the application:

```bash
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. The browser will request the Basic Auth credentials configured in `.env`.

## Docker

```bash
docker build -t invoice-intelligence .
docker run --env-file .env -p 8000:8000 \
  -v invoice-data:/app/data/private invoice-intelligence
```

Use HTTPS when exposing the app outside your machine. The built-in Basic Auth is a simple access gate, not a substitute for TLS, per-user authorization, audit logging, or a managed secret store in a production deployment.

## Publish a new GitHub repository

After unzipping this project on your machine and authenticating with GitHub CLI (`gh auth login`), run the included PowerShell helper from the project root:

```powershell
.\PUBLISH_TO_GITHUB.ps1
```

It creates `knightickkkk/invoice-intelligence` as a **private** repository and pushes the current `main` branch. Keep `.env` out of Git.

## API

- `GET /api/health` — server and model-configuration status (never returns secret values)
- `POST /api/documents` — upload a PDF and create a short-lived document session
- `POST /api/documents/{id}/analyze` — run flexible extraction with a requested field list and instructions
- `POST /api/documents/{id}/chat` — ask a question about the uploaded PDF
- `GET /api/documents/{id}` — retrieve the latest analysis
- `DELETE /api/documents/{id}` — delete the document session and its PDF

All application routes require HTTP Basic Auth. Uploaded PDFs are stored outside the web directory and removed when the session expires or is deleted. A server restart clears active document sessions, PDFs, and in-memory chat history.

## Tests

```bash
python -m unittest discover -s tests -v
```

Tests use a local fake endpoint. They do not require a real API key or send documents to an external service.
