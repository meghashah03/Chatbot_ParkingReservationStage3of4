from datetime import datetime

from app.models.reservation import ReservationRecord
from app.services import admin_notification_service


def build_reservation() -> ReservationRecord:
    return ReservationRecord(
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


def test_build_admin_notification_payload_contains_expected_keys():
    reservation = build_reservation()
    payload = admin_notification_service.build_admin_notification_payload(reservation)

    assert payload["reservation_id"] == 1
    assert payload["name"] == "Anna"
    assert payload["admin_status"] == "pending_admin_approval"
    assert payload["reservation_start"] == "2026-05-25T09:00:00"


def test_send_admin_notification_webhook_success(monkeypatch):
    reservation = build_reservation()

    monkeypatch.setattr(admin_notification_service, "ADMIN_NOTIFICATION_METHOD", "webhook")
    monkeypatch.setattr(admin_notification_service, "ADMIN_WEBHOOK_URL", "http://example.com/webhook")

    class DummyResponse:
        def raise_for_status(self):
            return None

    monkeypatch.setattr(admin_notification_service.requests, "post", lambda *args, **kwargs: DummyResponse())

    result = admin_notification_service.send_admin_notification(reservation)

    assert result.success is True
    assert "Webhook notification sent successfully" in result.message
    assert result.payload["reservation_id"] == reservation.id
