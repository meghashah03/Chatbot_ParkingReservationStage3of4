from datetime import datetime

from pydantic import BaseModel, Field


class ReservationCreate(BaseModel):
    name: str = Field(..., example="Anna")
    surname: str = Field(..., example="Ivanova")
    car_number: str = Field(..., example="AA1234BB")
    reservation_start: datetime = Field(..., example="2026-05-25T09:00:00")
    reservation_end: datetime = Field(..., example="2026-05-25T18:00:00")


class ReservationRecord(ReservationCreate):
    id: int
    status: str
    admin_status: str
    admin_comments: str | None = None
    approval_request_sent_at: datetime | None = None
    approval_response_at: datetime | None = None
    created_at: datetime

    class Config:
        orm_mode = True
