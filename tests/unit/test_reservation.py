import os
from datetime import datetime, timedelta

from app.models.reservation import ReservationCreate
from app.services import reservation_service


def test_save_reservation_and_list_records(tmp_path, monkeypatch):
    db_path = tmp_path / "reservations.db"
    monkeypatch.setattr(reservation_service, "DB_PATH", str(db_path))

    reservation_service.init_db()
    request = ReservationCreate(
        name="Anna",
        surname="Ivanova",
        car_number="AA1234BB",
        reservation_start=datetime.utcnow(),
        reservation_end=datetime.utcnow() + timedelta(hours=2),
    )

    record = reservation_service.save_reservation(request)

    assert record.id == 1
    assert record.name == "Anna"
    assert record.status == "pending_confirmation"

    all_records = reservation_service.list_reservations()
    assert len(all_records) == 1
    assert all_records[0].car_number == "AA1234BB"


def test_is_available_blocks_overlapping_periods(tmp_path, monkeypatch):
    db_path = tmp_path / "reservations.db"
    monkeypatch.setattr(reservation_service, "DB_PATH", str(db_path))

    reservation_service.init_db()
    start = datetime.utcnow()
    end = start + timedelta(hours=3)
    request = ReservationCreate(
        name="Viktor",
        surname="Petrov",
        car_number="BB2345CC",
        reservation_start=start,
        reservation_end=end,
    )

    reservation_service.save_reservation(request)
    overlapping_start = start + timedelta(hours=1)
    overlapping_end = end + timedelta(hours=1)

    assert not reservation_service.is_available(overlapping_start, overlapping_end)
    assert not reservation_service.is_available(start, end)
    assert reservation_service.is_available(end + timedelta(minutes=1), end + timedelta(hours=2))
