import os
from datetime import datetime
from typing import Any

from dotenv import load_dotenv
from langchain.agents.factory import create_agent
from langchain_openai.chat_models import ChatOpenAI

from app.models.reservation import ReservationRecord
from app.services.admin_notification_service import send_admin_notification

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
OPENAI_TEMPERATURE = float(os.getenv("OPENAI_TEMPERATURE", "0.2"))


def get_admin_agent() -> Any:
    """Create a LangChain agent that can send reservation approval requests to the administrator."""
    llm = ChatOpenAI(
        temperature=OPENAI_TEMPERATURE,
        model_name=OPENAI_MODEL,
        openai_api_key=OPENAI_API_KEY,
    )

    agent = create_agent(
        model=llm,
        tools=[_send_admin_tool],
        system_prompt=(
            "You are an admin escalation agent. Your task is to send reservation approval "
            "requests to the human administrator using the available notification tool. "
            "If you receive reservation details, call the tool with the reservation text."
        ),
        debug=False,
    )
    return agent


def _send_admin_tool(reservation_text: str) -> str:
    """Convert reservation text into a notification payload and send it."""
    # The admin agent passes a simple serialized reservation payload.
    # We assume the reservation details are provided with key/value pairs.
    data = _parse_reservation_text(reservation_text)
    if not data:
        return "Unable to parse reservation details for admin notification."

    try:
        reservation = ReservationRecord(
            id=int(data.get("reservation_id", 0)),
            name=data.get("name", ""),
            surname=data.get("surname", ""),
            car_number=data.get("car_number", ""),
            reservation_start=datetime.fromisoformat(data.get("reservation_start")) if data.get("reservation_start") else datetime.utcnow(),
            reservation_end=datetime.fromisoformat(data.get("reservation_end")) if data.get("reservation_end") else datetime.utcnow(),
            status=data.get("status", "pending_confirmation"),
            admin_status=data.get("admin_status", "pending_admin_approval"),
            admin_comments=None,
            approval_request_sent_at=None,
            approval_response_at=None,
            created_at=datetime.fromisoformat(data.get("created_at")) if data.get("created_at") else datetime.utcnow(),
        )
    except Exception as exc:
        return f"Failed to build reservation record: {exc}"

    result = send_admin_notification(reservation)
    return result.message


def _parse_reservation_text(reservation_text: str) -> dict[str, str]:
    parsed = {}
    for line in reservation_text.splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        parsed[key.strip().lower().replace(" ", "_")] = value.strip()
    return parsed


def send_reservation_for_admin_approval(reservation: ReservationRecord) -> str:
    """Send the reservation to the admin agent for human approval."""
    agent = get_admin_agent()
    reservation_text = (
        f"Reservation ID: {reservation.id}\n"
        f"Name: {reservation.name}\n"
        f"Surname: {reservation.surname}\n"
        f"Car number: {reservation.car_number}\n"
        f"Reservation start: {reservation.reservation_start.isoformat()}\n"
        f"Reservation end: {reservation.reservation_end.isoformat()}\n"
        f"Status: {reservation.status}\n"
        f"Admin status: {reservation.admin_status}\n"
    )

    response = agent.invoke(
        f"Please send this reservation request to the administrator for approval:\n{reservation_text}"
    )
    if isinstance(response, dict):
        return str(response.get("output", response))
    return str(response)
