from datetime import datetime
from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.chains.admin_agent import send_reservation_for_admin_approval
from app.chains.rag_chain import answer_question
from app.guardrails.filter import filter_response, is_blocked_text
from app.mcp.client import write_confirmed_reservation as mcp_write_confirmed_reservation
from app.models.reservation import ReservationCreate, ReservationRecord
from app.services.reservation_service import (
    init_db,
    get_reservation,
    is_available,
    list_reservations,
    save_reservation,
    update_admin_approval_request,
    update_admin_decision,
)

router = APIRouter()


class ChatRequest(BaseModel):
    question: str


class ChatResponse(BaseModel):
    answer: str
    source_texts: List[str]


class AdminResponse(BaseModel):
    reservation_id: int
    decision: str
    comments: str | None = None


@router.on_event("startup")
async def startup_event() -> None:
    init_db()


@router.get("/status")
def get_status() -> dict:
    return {"service": "parking-chatbot", "status": "running"}


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    if is_blocked_text(request.question):
        raise HTTPException(
            status_code=400,
            detail=(
                "Your question appears to request sensitive or private information. "
                "Please ask for general parking information instead."
            ),
        )

    result = answer_question(request.question)
    safe_answer = filter_response(result.answer)
    source_texts = [doc.page_content for doc in result.source_documents]
    return ChatResponse(answer=safe_answer, source_texts=source_texts)


@router.post("/reserve", response_model=ReservationRecord)
def create_reservation(request: ReservationCreate) -> ReservationRecord:
    if not is_available(request.reservation_start, request.reservation_end):
        raise HTTPException(
            status_code=409,
            detail="Requested parking period is not available. Please choose a different time.",
        )

    reservation = save_reservation(request)
    admin_response = send_reservation_for_admin_approval(reservation)

    if "failed" in admin_response.lower() or "unable" in admin_response.lower():
        raise HTTPException(
            status_code=502,
            detail=f"Failed to notify administrator: {admin_response}",
        )

    update_admin_approval_request(reservation.id, datetime.utcnow())
    return reservation


@router.post("/admin/respond", response_model=ReservationRecord)
def admin_respond(request: AdminResponse) -> ReservationRecord:
    reservation = get_reservation(request.reservation_id)
    if reservation is None:
        raise HTTPException(status_code=404, detail="Reservation not found.")

    normalized = request.decision.strip().lower()
    if normalized not in {"approved", "rejected"}:
        raise HTTPException(
            status_code=400,
            detail="Decision must be either 'approved' or 'rejected'.",
        )

    approval_time = datetime.utcnow()
    update_admin_decision(request.reservation_id, normalized, request.comments)
    updated = get_reservation(request.reservation_id)
    if updated is None:
        raise HTTPException(status_code=500, detail="Failed to retrieve updated reservation.")

    # When the admin approves, persist the confirmed reservation via the MCP server.
    if normalized == "approved":
        mcp_write_confirmed_reservation(updated, approval_time)

    return updated


@router.get("/admin/pending", response_model=List[ReservationRecord])
def get_pending_admin_reservations() -> List[ReservationRecord]:
    return [reservation for reservation in list_reservations() if reservation.admin_status == "pending_admin_approval"]


@router.get("/reservations", response_model=List[ReservationRecord])
def get_reservations() -> List[ReservationRecord]:
    return list_reservations()
