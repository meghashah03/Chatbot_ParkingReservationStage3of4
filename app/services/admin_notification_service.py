import os
import smtplib
from dataclasses import dataclass
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, Optional

import requests
from dotenv import load_dotenv

from app.models.reservation import ReservationRecord

load_dotenv()

ADMIN_NOTIFICATION_METHOD = os.getenv("ADMIN_NOTIFICATION_METHOD", "webhook")
ADMIN_WEBHOOK_URL = os.getenv("ADMIN_WEBHOOK_URL")
ADMIN_EMAIL_FROM = os.getenv("ADMIN_EMAIL_FROM")
ADMIN_EMAIL_TO = os.getenv("ADMIN_EMAIL_TO")
ADMIN_SMTP_SERVER = os.getenv("ADMIN_SMTP_SERVER")
ADMIN_SMTP_PORT = int(os.getenv("ADMIN_SMTP_PORT", "587"))
ADMIN_SMTP_USERNAME = os.getenv("ADMIN_SMTP_USERNAME")
ADMIN_SMTP_PASSWORD = os.getenv("ADMIN_SMTP_PASSWORD")


@dataclass
class AdminNotificationResult:
    success: bool
    message: str
    payload: Optional[Dict[str, Any]] = None


def build_admin_notification_payload(reservation: ReservationRecord) -> Dict[str, Any]:
    return {
        "reservation_id": reservation.id,
        "name": reservation.name,
        "surname": reservation.surname,
        "car_number": reservation.car_number,
        "reservation_start": reservation.reservation_start.isoformat(),
        "reservation_end": reservation.reservation_end.isoformat(),
        "status": reservation.status,
        "admin_status": reservation.admin_status,
    }


def send_admin_notification(reservation: ReservationRecord) -> AdminNotificationResult:
    payload = build_admin_notification_payload(reservation)

    if ADMIN_NOTIFICATION_METHOD == "webhook":
        if not ADMIN_WEBHOOK_URL:
            return AdminNotificationResult(False, "Missing ADMIN_WEBHOOK_URL environment variable", payload)

        try:
            response = requests.post(ADMIN_WEBHOOK_URL, json=payload, timeout=10)
            response.raise_for_status()
            return AdminNotificationResult(True, "Webhook notification sent successfully", payload)
        except Exception as exc:
            return AdminNotificationResult(False, f"Webhook notification failed: {exc}", payload)

    if ADMIN_NOTIFICATION_METHOD == "email":
        if not (ADMIN_EMAIL_FROM and ADMIN_EMAIL_TO and ADMIN_SMTP_SERVER and ADMIN_SMTP_USERNAME and ADMIN_SMTP_PASSWORD):
            return AdminNotificationResult(False, "Missing email notification environment settings", payload)
        return _send_email_notification(reservation, payload)

    return AdminNotificationResult(False, f"Unsupported ADMIN_NOTIFICATION_METHOD: {ADMIN_NOTIFICATION_METHOD}", payload)


def _send_email_notification(reservation: ReservationRecord, payload: Dict[str, Any]) -> AdminNotificationResult:
    subject = f"Parking Reservation Approval Request #{reservation.id}"
    body = (
        f"A new parking reservation requires approval:\n\n"
        f"Name: {reservation.name} {reservation.surname}\n"
        f"Car number: {reservation.car_number}\n"
        f"Start: {reservation.reservation_start.isoformat()}\n"
        f"End: {reservation.reservation_end.isoformat()}\n"
        f"Reservation status: {reservation.status}\n"
        f"Admin status: {reservation.admin_status}\n"
        f"\nPlease reply with approval or rejection."
    )

    message = MIMEMultipart()
    message["From"] = ADMIN_EMAIL_FROM
    message["To"] = ADMIN_EMAIL_TO
    message["Subject"] = subject
    message.attach(MIMEText(body, "plain"))

    try:
        with smtplib.SMTP(ADMIN_SMTP_SERVER, ADMIN_SMTP_PORT, timeout=10) as server:
            server.starttls()
            server.login(ADMIN_SMTP_USERNAME, ADMIN_SMTP_PASSWORD)
            server.sendmail(ADMIN_EMAIL_FROM, ADMIN_EMAIL_TO.split(","), message.as_string())
        return AdminNotificationResult(True, "Email notification sent successfully", payload)
    except Exception as exc:
        return AdminNotificationResult(False, f"Email notification failed: {exc}", payload)
