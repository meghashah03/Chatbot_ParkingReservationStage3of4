"""
MCP client — calls the MCP server's write_confirmed_reservation tool.

The server URL and API key are read from environment variables:
  MCP_SERVER_URL   — default: http://127.0.0.1:8001
  MCP_API_KEY      — must match the key configured on the MCP server
"""

import logging
import os
from datetime import datetime, timezone

import httpx
from dotenv import load_dotenv

from app.models.reservation import ReservationRecord

load_dotenv()

logger = logging.getLogger(__name__)

_MCP_SERVER_URL: str = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8001").rstrip("/")
_MCP_API_KEY: str = os.getenv("MCP_API_KEY", "")
_REQUEST_TIMEOUT: float = float(os.getenv("MCP_REQUEST_TIMEOUT", "10"))


def write_confirmed_reservation(
    reservation: ReservationRecord,
    approval_time: datetime | None = None,
) -> bool:
    """Call the MCP server to persist a confirmed reservation.

    Parameters
    ----------
    reservation:
        The approved ``ReservationRecord`` instance.
    approval_time:
        The moment the administrator approved the reservation.
        Defaults to the current UTC time when not provided.

    Returns
    -------
    bool
        ``True`` when the MCP server confirms a successful write;
        ``False`` on any network or server-side error.
    """
    if approval_time is None:
        approval_time = datetime.now(timezone.utc)

    payload = {
        "tool_name": "write_confirmed_reservation",
        "parameters": {
            "name": reservation.name,
            "surname": reservation.surname,
            "car_number": reservation.car_number,
            "reservation_start": reservation.reservation_start.isoformat(),
            "reservation_end": reservation.reservation_end.isoformat(),
            "approval_time": approval_time.isoformat(),
        },
    }

    try:
        with httpx.Client(timeout=_REQUEST_TIMEOUT) as client:
            response = client.post(
                f"{_MCP_SERVER_URL}/tools/call",
                json=payload,
                headers={"X-API-Key": _MCP_API_KEY},
            )
            response.raise_for_status()
            result = response.json()
            success = bool(result.get("success", False))
            if not success:
                logger.warning(
                    "MCP server reported failure for reservation %s: %s",
                    reservation.id,
                    result.get("message"),
                )
            return success
    except httpx.HTTPStatusError as exc:
        logger.error(
            "MCP server returned HTTP %s for reservation %s: %s",
            exc.response.status_code,
            reservation.id,
            exc.response.text,
        )
    except httpx.RequestError as exc:
        logger.error(
            "Network error calling MCP server for reservation %s: %s",
            reservation.id,
            exc,
        )
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Unexpected error calling MCP server for reservation %s: %s",
            reservation.id,
            exc,
        )
    return False
