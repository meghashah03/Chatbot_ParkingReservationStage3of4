"""
Unit tests for the MCP server (mcp_server/server.py).

Covers:
- Health-check endpoint (no auth required)
- Tool listing (requires valid API key)
- Successful write_confirmed_reservation tool call
- Unauthorised requests are rejected (401)
- Unknown tool name returns 404
- Invalid parameters return 422
- Bad datetime format is rejected by the validator
"""

import os
import pytest
from fastapi.testclient import TestClient

# Set a fixed API key before importing the server so the module-level
# _MCP_API_KEY is predictable inside tests.
os.environ["MCP_API_KEY"] = "test-secret-key-for-pytest"

from mcp_server.server import app  # noqa: E402 – must be after env setup

VALID_KEY = "test-secret-key-for-pytest"
HEADERS = {"X-API-Key": VALID_KEY}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

def test_health_check_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "parking-mcp-server"
    assert "timestamp" in body


def test_health_check_requires_no_auth(client):
    """Health endpoint must be reachable without an API key."""
    response = client.get("/health")
    assert response.status_code == 200


# ---------------------------------------------------------------------------
# Tool listing
# ---------------------------------------------------------------------------

def test_list_tools_returns_write_reservation_tool(client):
    response = client.get("/tools", headers=HEADERS)
    assert response.status_code == 200
    tools = response.json()
    names = [t["name"] for t in tools]
    assert "write_confirmed_reservation" in names


def test_list_tools_rejects_missing_api_key(client):
    response = client.get("/tools")
    assert response.status_code == 422  # missing required header → validation error


def test_list_tools_rejects_invalid_api_key(client):
    response = client.get("/tools", headers={"X-API-Key": "wrong-key"})
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# write_confirmed_reservation tool
# ---------------------------------------------------------------------------

_VALID_PARAMS = {
    "name": "Anna",
    "surname": "Ivanova",
    "car_number": "AA1234BB",
    "reservation_start": "2026-05-25T09:00:00",
    "reservation_end": "2026-05-25T18:00:00",
    "approval_time": "2026-05-27T12:00:00",
}


def test_write_reservation_creates_file_entry(client, tmp_path, monkeypatch):
    output_file = tmp_path / "confirmed.txt"
    monkeypatch.setattr("mcp_server.server._CONFIRMED_RESERVATIONS_FILE", str(output_file))

    response = client.post(
        "/tools/call",
        json={"tool_name": "write_confirmed_reservation", "parameters": _VALID_PARAMS},
        headers=HEADERS,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert output_file.exists()
    content = output_file.read_text(encoding="utf-8")
    assert "Anna Ivanova" in content
    assert "AA1234BB" in content
    assert "2026-05-25T09:00:00" in content
    assert "2026-05-27T12:00:00" in content


def test_write_reservation_appends_multiple_entries(client, tmp_path, monkeypatch):
    output_file = tmp_path / "confirmed.txt"
    monkeypatch.setattr("mcp_server.server._CONFIRMED_RESERVATIONS_FILE", str(output_file))

    for i in range(3):
        client.post(
            "/tools/call",
            json={"tool_name": "write_confirmed_reservation", "parameters": _VALID_PARAMS},
            headers=HEADERS,
        )

    lines = output_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3


def test_write_reservation_entry_format(client, tmp_path, monkeypatch):
    """Verify the pipe-delimited format: Name | Car Number | Period | Approval Time."""
    output_file = tmp_path / "confirmed.txt"
    monkeypatch.setattr("mcp_server.server._CONFIRMED_RESERVATIONS_FILE", str(output_file))

    client.post(
        "/tools/call",
        json={"tool_name": "write_confirmed_reservation", "parameters": _VALID_PARAMS},
        headers=HEADERS,
    )

    line = output_file.read_text(encoding="utf-8").strip()
    parts = [p.strip() for p in line.split("|")]
    assert len(parts) == 4
    assert parts[0] == "Anna Ivanova"
    assert parts[1] == "AA1234BB"
    assert "2026-05-25T09:00:00" in parts[2]
    assert "2026-05-25T18:00:00" in parts[2]
    assert parts[3] == "2026-05-27T12:00:00"


def test_write_reservation_rejects_missing_api_key(client):
    response = client.post(
        "/tools/call",
        json={"tool_name": "write_confirmed_reservation", "parameters": _VALID_PARAMS},
    )
    assert response.status_code == 422


def test_write_reservation_rejects_wrong_api_key(client):
    response = client.post(
        "/tools/call",
        json={"tool_name": "write_confirmed_reservation", "parameters": _VALID_PARAMS},
        headers={"X-API-Key": "not-the-right-key"},
    )
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Tool dispatch error cases
# ---------------------------------------------------------------------------

def test_unknown_tool_returns_404(client):
    response = client.post(
        "/tools/call",
        json={"tool_name": "nonexistent_tool", "parameters": {}},
        headers=HEADERS,
    )
    assert response.status_code == 404


def test_missing_required_parameter_returns_422(client):
    incomplete = {k: v for k, v in _VALID_PARAMS.items() if k != "car_number"}
    response = client.post(
        "/tools/call",
        json={"tool_name": "write_confirmed_reservation", "parameters": incomplete},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_invalid_datetime_format_returns_422(client):
    bad_params = {**_VALID_PARAMS, "reservation_start": "not-a-datetime"}
    response = client.post(
        "/tools/call",
        json={"tool_name": "write_confirmed_reservation", "parameters": bad_params},
        headers=HEADERS,
    )
    assert response.status_code == 422
