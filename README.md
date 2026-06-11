# Parking Reservation Chatbot (Stages 1, 2, 3)

This project implements a parking reservation assistant with:

- Stage 1: RAG chatbot, reservation API, guardrails, evaluation, and tests.
- Stage 2: human-in-the-loop administrator approval workflow.
- Stage 3: MCP server integration to persist confirmed reservations into file storage.

## Stage 3 Goal

After an administrator approves a reservation, the system must write one line to a text file using an MCP server.

Required output format:

Name | Car Number | Reservation Period | Approval Time

Example:

Anna Ivanova | AA1234BB | 2026-06-01T09:00:00 - 2026-06-01T18:00:00 | 2026-05-27T12:30:00+00:00

## What Was Implemented in Stage 3

1. MCP server (FastAPI) with secure tool endpoints.
2. MCP client in main application to call MCP tool after admin approval.
3. Route integration so approved reservations are written to file.
4. Automated tests for server and client paths.
5. Documentation for local execution and deployment.

## Stage 3 Components

- mcp_server/server.py
  - Exposes:
    - GET /health
    - GET /tools (API key protected)
    - POST /tools/call (API key protected)
  - Tool implemented: write_confirmed_reservation

- app/mcp/client.py
  - Sends approved reservation payload to MCP server.
  - Uses MCP_SERVER_URL and MCP_API_KEY from environment.

- app/api/routes.py
  - In POST /api/admin/respond:
    - when decision is approved, calls MCP client write_confirmed_reservation().

- data/confirmed_reservations.txt
  - Runtime-created storage file with one line per approved reservation.

## Prerequisites

- Python 3.11+
- Windows PowerShell (commands below are PowerShell)

## Installation

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Environment Variables

Create a .env file in project root.

### Core app variables

```env
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=gpt-3.5-turbo
OPENAI_TEMPERATURE=0.2
EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2
```

### Stage 2 admin notification variables

```env
ADMIN_NOTIFICATION_METHOD=webhook
ADMIN_WEBHOOK_URL=https://your-webhook-endpoint
```

If using email instead of webhook:

```env
ADMIN_NOTIFICATION_METHOD=email
ADMIN_EMAIL_FROM=sender@example.com
ADMIN_EMAIL_TO=admin@example.com
ADMIN_SMTP_SERVER=smtp.example.com
ADMIN_SMTP_PORT=587
ADMIN_SMTP_USERNAME=smtp-user
ADMIN_SMTP_PASSWORD=smtp-password
```

### Stage 3 MCP variables

```env
MCP_API_KEY=your_strong_random_secret
MCP_SERVER_URL=http://127.0.0.1:8001
CONFIRMED_RESERVATIONS_FILE=data/confirmed_reservations.txt
ENABLE_DOCS=false
```

Important:

- MCP_API_KEY must match on both sides (MCP server and main app).
- Do not commit real secrets to Git.

## Generate MCP API Key

Use one of these commands:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

or:

```powershell
[Convert]::ToHexString((1..32 | ForEach-Object {Get-Random -Minimum 0 -Maximum 256}))
```

## Run Stage 3 Locally

Use two terminals.

### Terminal 1: Start MCP server

```powershell
cd C:\Users\MeghaShah\Desktop\Chatbot_parkingReservation
.\venv\Scripts\Activate.ps1
python -m uvicorn mcp_server.server:app --host 127.0.0.1 --port 8001
```

### Terminal 2: Start main app

```powershell
cd C:\Users\MeghaShah\Desktop\Chatbot_parkingReservation
.\venv\Scripts\Activate.ps1
python main.py
```

Main app URL: http://127.0.0.1:8000

## Stage 3 Execution Steps (End-to-End)

1. Create reservation:

```powershell
Invoke-RestMethod -Method POST -Uri "http://127.0.0.1:8000/api/reserve" `
  -ContentType "application/json" `
  -Body '{"name":"Anna","surname":"Ivanova","car_number":"AA1234BB","reservation_start":"2026-06-01T09:00:00","reservation_end":"2026-06-01T18:00:00"}'
```

2. Note reservation id from response.

3. Approve reservation as admin:

```powershell
Invoke-RestMethod -Method POST -Uri "http://127.0.0.1:8000/api/admin/respond" `
  -ContentType "application/json" `
  -Body '{"reservation_id":1,"decision":"approved","comments":"Approved"}'
```

4. Verify file write:

```powershell
Get-Content data\confirmed_reservations.txt
```

Expected result: one new line in required format.

## How Stage 3 Works Internally

1. POST /api/admin/respond receives admin decision.
2. Reservation status is updated in SQLite.
3. If decision is approved, main app calls app/mcp/client.py.
4. Client sends POST /tools/call to MCP server with tool_name write_confirmed_reservation.
5. MCP server validates API key, validates payload, appends formatted line to file.
6. Storage file keeps durable record of approvals.

## Stage 3 Security Controls

- API key required for MCP tool endpoints.
- Constant-time key comparison using secrets.compare_digest.
- Server binds to localhost by default in direct run mode.
- Global exception handler avoids exposing stack traces.
- Docs are disabled unless ENABLE_DOCS=true.

## Automated Tests

Run all unit tests:

```powershell
python -m pytest tests/unit -q
```

Run Stage 3 specific tests:

```powershell
python -m pytest tests/unit/test_mcp_server.py tests/unit/test_mcp_client.py -v
```

## Stage 3 Deployment on Render

Use one Render Web Service for MCP server.

1. Create new service: Web Service.
2. Connect repository.
3. Configure:
   - Build Command: pip install -r requirements.txt
   - Start Command: python -m uvicorn mcp_server.server:app --host 0.0.0.0 --port $PORT
4. Add environment variables in Render:
   - MCP_API_KEY
   - CONFIRMED_RESERVATIONS_FILE=data/confirmed_reservations.txt
   - ENABLE_DOCS=false
5. Deploy.
6. Copy service URL, then set in main app env:
   - MCP_SERVER_URL=https://your-mcp-service.onrender.com
   - MCP_API_KEY same value as Render MCP_API_KEY

## Troubleshooting

### Error: No module named pytest

Cause: system Python used instead of venv.

Fix:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest tests/unit -q
```

### MCP write not happening after approval

Check:

1. Decision is exactly approved.
2. MCP server is running and reachable.
3. MCP_SERVER_URL is correct.
4. MCP_API_KEY matches on both services.
5. Review app logs for HTTP/network errors from app/mcp/client.py.

### Unauthorized from MCP server

Cause: invalid X-API-Key.

Fix: rotate key and update both MCP server env and main app env.

## Repository Structure (Relevant to Stage 3)

```text
app/
  api/
    routes.py
  mcp/
    client.py
mcp_server/
  server.py
data/
  confirmed_reservations.txt
tests/
  unit/
    test_mcp_server.py
    test_mcp_client.py
```

## Submission Checklist for Stage 3

- MCP server integrated and reachable.
- Approved reservations are appended to storage file.
- Entry format matches assignment requirement.
- Security controls implemented (API key, auth checks).
- Tests executed successfully.
- README includes setup, usage, and verification steps.
