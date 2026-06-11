import os
import sqlite3
from datetime import datetime
from typing import List

from app.models.reservation import ReservationCreate, ReservationRecord

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "reservations.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reservations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                surname TEXT NOT NULL,
                car_number TEXT NOT NULL,
                reservation_start TEXT NOT NULL,
                reservation_end TEXT NOT NULL,
                status TEXT NOT NULL,
                admin_status TEXT NOT NULL,
                admin_comments TEXT,
                approval_request_sent_at TEXT,
                approval_response_at TEXT,
                created_at TEXT NOT NULL
            )
            """
        )

        existing_columns = {row[1] for row in conn.execute("PRAGMA table_info(reservations)").fetchall()}
        if "admin_status" not in existing_columns:
            conn.execute(
                "ALTER TABLE reservations ADD COLUMN admin_status TEXT NOT NULL DEFAULT 'pending_admin_approval'"
            )
        if "admin_comments" not in existing_columns:
            conn.execute("ALTER TABLE reservations ADD COLUMN admin_comments TEXT")
        if "approval_request_sent_at" not in existing_columns:
            conn.execute("ALTER TABLE reservations ADD COLUMN approval_request_sent_at TEXT")
        if "approval_response_at" not in existing_columns:
            conn.execute("ALTER TABLE reservations ADD COLUMN approval_response_at TEXT")

        conn.commit()


def save_reservation(request: ReservationCreate) -> ReservationRecord:
    created_at = datetime.utcnow().isoformat()
    status = "pending_confirmation"
    admin_status = "pending_admin_approval"
    approval_request_sent_at = None
    approval_response_at = None

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO reservations (
                name,
                surname,
                car_number,
                reservation_start,
                reservation_end,
                status,
                admin_status,
                admin_comments,
                approval_request_sent_at,
                approval_response_at,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                request.name,
                request.surname,
                request.car_number,
                request.reservation_start.isoformat(),
                request.reservation_end.isoformat(),
                status,
                admin_status,
                None,
                approval_request_sent_at,
                approval_response_at,
                created_at,
            ),
        )
        conn.commit()
        record_id = cursor.lastrowid

    return ReservationRecord(
        id=record_id,
        name=request.name,
        surname=request.surname,
        car_number=request.car_number,
        reservation_start=request.reservation_start,
        reservation_end=request.reservation_end,
        status=status,
        admin_status=admin_status,
        admin_comments=None,
        approval_request_sent_at=None,
        approval_response_at=None,
        created_at=datetime.fromisoformat(created_at),
    )


def list_reservations() -> List[ReservationRecord]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM reservations ORDER BY created_at DESC").fetchall()

    result = []
    for row in rows:
        result.append(
            ReservationRecord(
                id=row["id"],
                name=row["name"],
                surname=row["surname"],
                car_number=row["car_number"],
                reservation_start=datetime.fromisoformat(row["reservation_start"]),
                reservation_end=datetime.fromisoformat(row["reservation_end"]),
                status=row["status"],
                admin_status=row["admin_status"],
                admin_comments=row["admin_comments"],
                approval_request_sent_at=(datetime.fromisoformat(row["approval_request_sent_at"]) if row["approval_request_sent_at"] else None),
                approval_response_at=(datetime.fromisoformat(row["approval_response_at"]) if row["approval_response_at"] else None),
                created_at=datetime.fromisoformat(row["created_at"]),
            )
        )
    return result


def is_available(start: datetime, end: datetime) -> bool:
    if start >= end:
        return False

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT 1 FROM reservations
            WHERE NOT (
                reservation_end <= ? OR reservation_start >= ?
            )
            LIMIT 1
            """,
            (start.isoformat(), end.isoformat()),
        ).fetchone()

    return rows is None


def get_reservation(reservation_id: int) -> ReservationRecord | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM reservations WHERE id = ?",
            (reservation_id,),
        ).fetchone()

    if row is None:
        return None

    return ReservationRecord(
        id=row["id"],
        name=row["name"],
        surname=row["surname"],
        car_number=row["car_number"],
        reservation_start=datetime.fromisoformat(row["reservation_start"]),
        reservation_end=datetime.fromisoformat(row["reservation_end"]),
        status=row["status"],
        admin_status=row["admin_status"],
        admin_comments=row["admin_comments"],
        approval_request_sent_at=(datetime.fromisoformat(row["approval_request_sent_at"]) if row["approval_request_sent_at"] else None),
        approval_response_at=(datetime.fromisoformat(row["approval_response_at"]) if row["approval_response_at"] else None),
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def update_admin_approval_request(reservation_id: int, sent_at: datetime) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE reservations SET admin_status = ?, approval_request_sent_at = ? WHERE id = ?",
            ("pending_admin_approval", sent_at.isoformat(), reservation_id),
        )
        conn.commit()


def update_admin_decision(reservation_id: int, decision: str, comments: str | None = None) -> None:
    response_at = datetime.utcnow().isoformat()
    admin_status = "approved" if decision == "approved" else "rejected"
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE reservations
            SET admin_status = ?, status = ?, admin_comments = ?, approval_response_at = ?
            WHERE id = ?
            """,
            (admin_status, admin_status, comments, response_at, reservation_id),
        )
        conn.commit()
