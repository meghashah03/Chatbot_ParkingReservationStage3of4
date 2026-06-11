"""
Unit tests for the MCP client (app/mcp/client.py).

Covers:
- Successful call returns True
- Server-side failure (success=False) returns False
- HTTP error response returns False
- Network/connection error returns False
- Default approval_time is set when not provided
"""

import os
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

os.environ.setdefault("MCP_API_KEY", "test-key")
os.environ.setdefault("MCP_SERVER_URL", "http://127.0.0.1:8001")

import httpx

from app.mcp import client as mcp_client
from app.models.reservation import ReservationRecord


@pytest.fixture()
def sample_reservation() -> ReservationRecord:
    now = datetime.now(timezone.utc)
    return ReservationRecord(
        id=42,
        name="Anna",
        surname="Ivanova",
        car_number="AA1234BB",
        reservation_start=now,
        reservation_end=now + timedelta(hours=8),
        status="confirmed",
        admin_status="approved",
        created_at=now,
    )


def _mock_response(json_body: dict, status_code: int = 200) -> MagicMock:
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status_code
    resp.json.return_value = json_body
    resp.raise_for_status = MagicMock()
    if status_code >= 400:
        resp.raise_for_status.side_effect = httpx.HTTPStatusError(
            "error", request=MagicMock(), response=resp
        )
    return resp


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_write_confirmed_reservation_returns_true_on_success(sample_reservation):
    mock_resp = _mock_response({"success": True, "message": "OK", "tool_name": "write_confirmed_reservation"})
    with patch("app.mcp.client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_resp
        result = mcp_client.write_confirmed_reservation(sample_reservation)
    assert result is True


def test_write_confirmed_reservation_uses_utc_default_approval_time(sample_reservation):
    """When approval_time is not supplied it should be close to utcnow."""
    mock_resp = _mock_response({"success": True, "message": "OK", "tool_name": "write_confirmed_reservation"})
    with patch("app.mcp.client.httpx.Client") as mock_client_cls:
        mock_post = mock_client_cls.return_value.__enter__.return_value.post
        mock_post.return_value = mock_resp
        mcp_client.write_confirmed_reservation(sample_reservation)
        _, call_kwargs = mock_post.call_args
        sent_approval_time = call_kwargs["json"]["parameters"]["approval_time"]
    # The sent timestamp should be parseable and within the last 5 seconds
    parsed = datetime.fromisoformat(sent_approval_time)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    delta = abs((datetime.now(timezone.utc) - parsed).total_seconds())
    assert delta < 5


# ---------------------------------------------------------------------------
# Failure cases
# ---------------------------------------------------------------------------

def test_write_confirmed_reservation_returns_false_when_server_reports_failure(sample_reservation):
    mock_resp = _mock_response({"success": False, "message": "Disk full", "tool_name": "write_confirmed_reservation"})
    with patch("app.mcp.client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_resp
        result = mcp_client.write_confirmed_reservation(sample_reservation)
    assert result is False


def test_write_confirmed_reservation_returns_false_on_http_error(sample_reservation):
    mock_resp = _mock_response({}, status_code=401)
    with patch("app.mcp.client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_resp
        result = mcp_client.write_confirmed_reservation(sample_reservation)
    assert result is False


def test_write_confirmed_reservation_returns_false_on_network_error(sample_reservation):
    with patch("app.mcp.client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.side_effect = (
            httpx.ConnectError("connection refused")
        )
        result = mcp_client.write_confirmed_reservation(sample_reservation)
    assert result is False


def test_write_confirmed_reservation_returns_false_on_unexpected_exception(sample_reservation):
    with patch("app.mcp.client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.side_effect = RuntimeError("boom")
        result = mcp_client.write_confirmed_reservation(sample_reservation)
    assert result is False


# ---------------------------------------------------------------------------
# Payload structure
# ---------------------------------------------------------------------------

def test_write_confirmed_reservation_sends_correct_payload(sample_reservation):
    approval = datetime(2026, 5, 27, 12, 0, 0, tzinfo=timezone.utc)
    mock_resp = _mock_response({"success": True, "message": "OK", "tool_name": "write_confirmed_reservation"})
    with patch("app.mcp.client.httpx.Client") as mock_client_cls:
        mock_post = mock_client_cls.return_value.__enter__.return_value.post
        mock_post.return_value = mock_resp
        mcp_client.write_confirmed_reservation(sample_reservation, approval_time=approval)
        _, call_kwargs = mock_post.call_args

    payload = call_kwargs["json"]
    assert payload["tool_name"] == "write_confirmed_reservation"
    params = payload["parameters"]
    assert params["name"] == "Anna"
    assert params["surname"] == "Ivanova"
    assert params["car_number"] == "AA1234BB"
    assert "2026-05-27" in params["approval_time"]
