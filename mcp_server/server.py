"""
MCP (Model Context Protocol) server for processing confirmed parking reservations.

Exposes a 'write_confirmed_reservation' tool that appends approved reservation
details to a persistent text file in the format:
  Name | Car Number | Reservation Period | Approval Time

Security: all tool endpoints require a shared-secret API key passed via the
X-API-Key request header.  The key is compared with secrets.compare_digest to
prevent timing-based attacks.
"""

import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import uvicorn
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

load_dotenv()

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

_MCP_API_KEY: str = os.getenv("MCP_API_KEY", "")
if not _MCP_API_KEY:
    # Generate a random key at startup when none is configured so the server
    # never runs without authentication. The generated key is printed once so
    # operators can copy it into their .env file.
    _MCP_API_KEY = secrets.token_hex(32)
    print(
        "[MCP server] WARNING: MCP_API_KEY not set in environment. "
        f"Using auto-generated key for this session: {_MCP_API_KEY}"
    )

_CONFIRMED_RESERVATIONS_FILE: str = os.getenv(
    "CONFIRMED_RESERVATIONS_FILE",
    str(Path(__file__).resolve().parent.parent / "data" / "confirmed_reservations.txt"),
)

# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Parking Reservation MCP Server",
    description=(
        "A lightweight MCP-compatible server that writes confirmed parking "
        "reservations to durable storage."
    ),
    version="1.0.0",
    # Disable interactive docs in production to reduce attack surface.
    # Set ENABLE_DOCS=true to re-enable during development.
    docs_url="/docs" if os.getenv("ENABLE_DOCS", "false").lower() == "true" else None,
    redoc_url=None,
)


# ---------------------------------------------------------------------------
# Security: API key dependency
# ---------------------------------------------------------------------------

def _verify_api_key(x_api_key: str = Header(..., alias="X-API-Key")) -> None:
    """Reject requests whose X-API-Key header does not match the configured key.

    Uses secrets.compare_digest to guard against timing-based side-channel
    attacks on the secret comparison.
    """
    if not secrets.compare_digest(x_api_key.encode(), _MCP_API_KEY.encode()):
        raise HTTPException(status_code=401, detail="Unauthorized: invalid API key.")


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class WriteReservationParams(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, examples=["Anna"])
    surname: str = Field(..., min_length=1, max_length=100, examples=["Ivanova"])
    car_number: str = Field(..., min_length=1, max_length=20, examples=["AA1234BB"])
    reservation_start: str = Field(
        ..., examples=["2026-05-25T09:00:00"], description="ISO 8601 start datetime"
    )
    reservation_end: str = Field(
        ..., examples=["2026-05-25T18:00:00"], description="ISO 8601 end datetime"
    )
    approval_time: str = Field(
        ..., examples=["2026-05-27T12:00:00"], description="ISO 8601 approval datetime"
    )

    @field_validator("reservation_start", "reservation_end", "approval_time")
    @classmethod
    def _validate_iso_datetime(cls, value: str) -> str:
        try:
            datetime.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"Expected ISO 8601 datetime, got: {value!r}") from exc
        return value


class ToolCallRequest(BaseModel):
    tool_name: str = Field(..., examples=["write_confirmed_reservation"])
    parameters: Dict[str, Any] = Field(default_factory=dict)


class ToolCallResponse(BaseModel):
    tool_name: str
    success: bool
    message: str
    data: Dict[str, Any] | None = None


class ToolInfo(BaseModel):
    name: str
    description: str
    parameters: Dict[str, Any]


# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------

AVAILABLE_TOOLS: List[ToolInfo] = [
    ToolInfo(
        name="write_confirmed_reservation",
        description=(
            "Append a confirmed parking reservation to the persistent storage file. "
            "Each entry is written in the format: "
            "Name | Car Number | Reservation Period | Approval Time."
        ),
        parameters={
            "name": {"type": "string", "description": "First name of the driver"},
            "surname": {"type": "string", "description": "Surname of the driver"},
            "car_number": {"type": "string", "description": "Vehicle plate number"},
            "reservation_start": {
                "type": "string",
                "description": "ISO 8601 start datetime of the reservation",
            },
            "reservation_end": {
                "type": "string",
                "description": "ISO 8601 end datetime of the reservation",
            },
            "approval_time": {
                "type": "string",
                "description": "ISO 8601 datetime when admin approved the reservation",
            },
        },
    )
]


# ---------------------------------------------------------------------------
# Tool implementation
# ---------------------------------------------------------------------------

def _do_write_confirmed_reservation(params: WriteReservationParams) -> ToolCallResponse:
    """Append one confirmed-reservation entry to the storage file."""
    try:
        output_path = Path(_CONFIRMED_RESERVATIONS_FILE)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        full_name = f"{params.name} {params.surname}"
        period = f"{params.reservation_start} - {params.reservation_end}"
        entry = f"{full_name} | {params.car_number} | {period} | {params.approval_time}\n"

        with output_path.open("a", encoding="utf-8") as fh:
            fh.write(entry)

        return ToolCallResponse(
            tool_name="write_confirmed_reservation",
            success=True,
            message="Reservation successfully written to storage.",
            data={"entry": entry.strip(), "file": str(output_path)},
        )
    except OSError as exc:
        return ToolCallResponse(
            tool_name="write_confirmed_reservation",
            success=False,
            message=f"Failed to write reservation to storage: {exc}",
        )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health", tags=["System"])
def health_check() -> Dict[str, str]:
    """Public health-check endpoint — no authentication required."""
    return {
        "status": "ok",
        "service": "parking-mcp-server",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get(
    "/tools",
    response_model=List[ToolInfo],
    dependencies=[Depends(_verify_api_key)],
    tags=["MCP"],
)
def list_tools() -> List[ToolInfo]:
    """Return the catalogue of tools exposed by this MCP server."""
    return AVAILABLE_TOOLS


@app.post(
    "/tools/call",
    response_model=ToolCallResponse,
    dependencies=[Depends(_verify_api_key)],
    tags=["MCP"],
)
def call_tool(request: ToolCallRequest) -> ToolCallResponse:
    """Dispatch a tool call by name.

    Currently supported tools:
    - ``write_confirmed_reservation``
    """
    if request.tool_name == "write_confirmed_reservation":
        try:
            params = WriteReservationParams(**request.parameters)
        except Exception as exc:
            raise HTTPException(
                status_code=422, detail=f"Invalid parameters for tool: {exc}"
            )
        return _do_write_confirmed_reservation(params)

    raise HTTPException(
        status_code=404, detail=f"Tool '{request.tool_name}' is not registered on this server."
    )


# ---------------------------------------------------------------------------
# Global error handler — never leak internal stack traces
# ---------------------------------------------------------------------------

@app.exception_handler(Exception)
async def _global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."},
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    uvicorn.run(
        "mcp_server.server:app",
        host="127.0.0.1",  # bind only to localhost — use a reverse proxy for external access
        port=8001,
        reload=False,
    )
