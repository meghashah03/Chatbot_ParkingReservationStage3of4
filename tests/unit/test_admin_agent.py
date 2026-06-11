from datetime import datetime

from app.chains import admin_agent
from app.models.reservation import ReservationRecord


def test_parse_reservation_text_extracts_fields():
    source_text = (
        "Reservation ID: 1\n"
        "Name: Anna\n"
        "Surname: Ivanova\n"
        "Car number: AA1234BB\n"
        "Reservation start: 2026-05-25T09:00:00\n"
        "Reservation end: 2026-05-25T11:00:00\n"
        "Status: pending_confirmation\n"
        "Admin status: pending_admin_approval\n"
    )

    parsed = admin_agent._parse_reservation_text(source_text)

    assert parsed["reservation_id"] == "1"
    assert parsed["name"] == "Anna"
    assert parsed["admin_status"] == "pending_admin_approval"


def test_send_reservation_for_admin_approval_uses_agent(monkeypatch):
    reservation = ReservationRecord(
        id=1,
        name="Anna",
        surname="Ivanova",
        car_number="AA1234BB",
        reservation_start=datetime(2026, 5, 25, 9, 0, 0),
        reservation_end=datetime(2026, 5, 25, 11, 0, 0),
        status="pending_confirmation",
        admin_status="pending_admin_approval",
        admin_comments=None,
        approval_request_sent_at=None,
        approval_response_at=None,
        created_at=datetime(2026, 5, 21, 12, 0, 0),
    )

    called = {}

    def fake_create_agent(model, tools, system_prompt, debug):
        called["tools"] = tools

        class DummyAgent:
            def invoke(self, input_text):
                return "admin notification queued"

        return DummyAgent()

    monkeypatch.setattr(admin_agent, "create_agent", fake_create_agent)
    monkeypatch.setattr(admin_agent, "ChatOpenAI", lambda *args, **kwargs: object())

    result = admin_agent.send_reservation_for_admin_approval(reservation)

    assert result == "admin notification queued"
    assert "tools" in called
    assert len(called["tools"]) == 1
