from fastapi.testclient import TestClient

from main import app
from app.services import reservation_service


def test_status_endpoint_returns_service_status():
    with TestClient(app) as client:
        response = client.get("/api/status")

    assert response.status_code == 200
    assert response.json()["service"] == "parking-chatbot"
    assert response.json()["status"] == "running"


def test_reserve_endpoint_creates_reservation(tmp_path, monkeypatch):
    from app.api import routes

    db_path = tmp_path / "reservations.db"
    monkeypatch.setattr(reservation_service, "DB_PATH", str(db_path))
    monkeypatch.setattr(routes, "send_reservation_for_admin_approval", lambda reservation: "Notification sent")

    payload = {
        "name": "Anna",
        "surname": "Ivanova",
        "car_number": "AA1234BB",
        "reservation_start": "2026-05-25T09:00:00",
        "reservation_end": "2026-05-25T11:00:00",
    }

    with TestClient(app) as client:
        response = client.post("/api/reserve", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Anna"
    assert body["status"] == "pending_confirmation"


def test_admin_pending_endpoint_returns_pending_reservations(tmp_path, monkeypatch):
    from app.api import routes

    db_path = tmp_path / "reservations.db"
    monkeypatch.setattr(reservation_service, "DB_PATH", str(db_path))
    monkeypatch.setattr(routes, "send_reservation_for_admin_approval", lambda reservation: "Notification sent")

    payload = {
        "name": "Anna",
        "surname": "Ivanova",
        "car_number": "AA1234BB",
        "reservation_start": "2026-05-25T09:00:00",
        "reservation_end": "2026-05-25T11:00:00",
    }

    with TestClient(app) as client:
        reserve_response = client.post("/api/reserve", json=payload)
        assert reserve_response.status_code == 200

        pending_response = client.get("/api/admin/pending")

    assert pending_response.status_code == 200
    assert len(pending_response.json()) == 1
    assert pending_response.json()[0]["admin_status"] == "pending_admin_approval"


def test_admin_respond_endpoint_updates_reservation_status(tmp_path, monkeypatch):
    from app.api import routes

    db_path = tmp_path / "reservations.db"
    monkeypatch.setattr(reservation_service, "DB_PATH", str(db_path))
    monkeypatch.setattr(routes, "send_reservation_for_admin_approval", lambda reservation: "Notification sent")

    payload = {
        "name": "Anna",
        "surname": "Ivanova",
        "car_number": "AA1234BB",
        "reservation_start": "2026-05-25T09:00:00",
        "reservation_end": "2026-05-25T11:00:00",
    }

    with TestClient(app) as client:
        reserve_response = client.post("/api/reserve", json=payload)
        assert reserve_response.status_code == 200
        reservation_id = reserve_response.json()["id"]

        response = client.post(
            "/api/admin/respond",
            json={
                "reservation_id": reservation_id,
                "decision": "approved",
                "comments": "Approved by admin",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["admin_status"] == "approved"
    assert body["status"] == "approved"
    assert body["admin_comments"] == "Approved by admin"
