"""Pydantic v2 request/response schemas with strict validation."""
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
URL_RE = re.compile(r"^https?://[^\s]+$", re.IGNORECASE)

EventType = Literal["reception", "marriage"]
TableCondition = Literal["Available", "Occupied", "Damaged", "Under Maintenance", "Unavailable"]


def normalize_phone(phone: str) -> str:
    return re.sub(r"[\s\-]+", "", (phone or "").strip())


def _validate_password(v: str) -> str:
    if len(v) < 8 or not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("Password must be at least 8 characters and include a letter and a number.")
    return v


class OrganiserRegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=190)
    phone: str = Field(min_length=8, max_length=24)
    password: str = Field(min_length=8, max_length=128)
    wedding_name: str | None = Field(default=None, max_length=160)
    couple_names: str | None = Field(default=None, max_length=160)
    wedding_date: str | None = Field(default=None, max_length=20)
    marriage_time: str = Field(default="09:30", max_length=20)
    marriage_venue: str | None = Field(default=None, max_length=300)
    reception_date: str | None = Field(default=None, max_length=20)
    reception_time: str = Field(default="19:00", max_length=20)
    reception_venue: str | None = Field(default=None, max_length=300)
    normal_tables_count: int = Field(default=6, ge=1, le=40)
    seats_per_table: int = Field(default=8, ge=2, le=24)
    wheelchair_spaces: int = Field(default=2, ge=0, le=40)
    emergency_tables_count: int = Field(default=2, ge=0, le=10)
    gift_notes: str = Field(default="", max_length=500)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        c = v.strip().lower()
        if not EMAIL_RE.match(c):
            raise ValueError("Enter a valid email address.")
        return c

    @field_validator("password")
    @classmethod
    def check_pw(cls, v: str) -> str:
        return _validate_password(v)


class GuestRegisterIn(BaseModel):
    wedding_code: str = Field(min_length=4, max_length=32)
    full_name: str = Field(min_length=2, max_length=140)
    invitation_id: str = Field(min_length=2, max_length=48)
    phone: str = Field(min_length=8, max_length=24)
    password: str = Field(min_length=8, max_length=128)
    attending_count: int = Field(default=1, ge=1, le=20)
    family_count: int = Field(default=0, ge=0, le=19)
    group_name: str = Field(default="", max_length=120)
    family_seating_pref: str = Field(default="", max_length=240)
    has_wheelchair: bool = False
    wheelchair_count: int = Field(default=0, ge=0, le=20)
    assistance_count: int = Field(default=0, ge=0, le=20)
    accessible_guest_names: str = Field(default="", max_length=400)
    accessibility_notes: str = Field(default="", max_length=500)
    food_preference: str = Field(default="Vegetarian", max_length=80)
    priority_seating: bool = False

    @field_validator("password")
    @classmethod
    def check_pw(cls, v: str) -> str:
        return _validate_password(v)


class LoginIn(BaseModel):
    role: Literal["organiser", "guest"] = "organiser"
    email: str | None = Field(default=None, max_length=190)
    wedding_code: str | None = Field(default=None, max_length=32)
    identifier: str | None = Field(default=None, max_length=120)
    password: str = Field(min_length=1, max_length=128)


class WeddingCreateIn(BaseModel):
    wedding_name: str = Field(min_length=2, max_length=160)
    couple_names: str = Field(min_length=2, max_length=160)
    wedding_date: str = Field(min_length=4, max_length=20)
    marriage_time: str = Field(default="09:30", max_length=20)
    marriage_venue: str = Field(min_length=2, max_length=300)
    reception_date: str | None = Field(default=None, max_length=20)
    reception_time: str = Field(default="19:00", max_length=20)
    reception_venue: str | None = Field(default=None, max_length=300)
    normal_tables_count: int = Field(default=6, ge=1, le=40)
    seats_per_table: int = Field(default=8, ge=2, le=24)
    wheelchair_spaces: int = Field(default=2, ge=0, le=40)
    emergency_tables_count: int = Field(default=2, ge=0, le=10)
    gift_notes: str = Field(default="", max_length=500)


class WeddingUpdateIn(BaseModel):
    wedding_name: str | None = Field(default=None, max_length=160)
    couple_names: str | None = Field(default=None, max_length=160)
    wedding_date: str | None = Field(default=None, max_length=20)
    marriage_time: str | None = Field(default=None, max_length=20)
    marriage_venue: str | None = Field(default=None, max_length=300)
    reception_date: str | None = Field(default=None, max_length=20)
    reception_time: str | None = Field(default=None, max_length=20)
    reception_venue: str | None = Field(default=None, max_length=300)
    gift_notes: str | None = Field(default=None, max_length=500)


class GuestUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=140)
    phone: str | None = Field(default=None, min_length=8, max_length=24)
    attending_count: int | None = Field(default=None, ge=1, le=20)
    family_count: int | None = Field(default=None, ge=0, le=19)
    group_name: str | None = Field(default=None, max_length=120)
    family_seating_pref: str | None = Field(default=None, max_length=240)
    food_preference: str | None = Field(default=None, max_length=80)
    priority_seating: bool | None = None
    has_wheelchair: bool | None = None
    wheelchair_count: int | None = Field(default=None, ge=0, le=20)
    assistance_count: int | None = Field(default=None, ge=0, le=20)
    accessible_guest_names: str | None = Field(default=None, max_length=400)
    accessibility_notes: str | None = Field(default=None, max_length=500)
    cancelled: bool | None = None


class WalkInIn(BaseModel):
    event_type: EventType = "reception"
    full_name: str = Field(min_length=2, max_length=140)
    phone: str = Field(default="9000000000", max_length=24)
    attending_count: int = Field(default=1, ge=1, le=20)
    has_wheelchair: bool = False
    wheelchair_count: int = Field(default=0, ge=0, le=20)


class AllocateIn(BaseModel):
    event_type: EventType = "reception"
    preserve_existing: bool = True


class MoveAssignmentIn(BaseModel):
    target_table_id: int = Field(ge=1)
    event_type: EventType | None = None


class ManualMoveIn(BaseModel):
    event_type: EventType = "reception"
    guest_id: int = Field(ge=1)
    target_table_id: int = Field(ge=1)


class CheckInScanIn(BaseModel):
    event_type: EventType = "reception"
    qr_payload: str = Field(min_length=3, max_length=200)


class CheckInManualIn(BaseModel):
    event_type: EventType = "reception"
    guest_id: int | None = Field(default=None, ge=1)
    registration_id: str | None = Field(default=None, max_length=64)


class TableCreateIn(BaseModel):
    wedding_id: int = Field(ge=1)
    event_type: EventType = "reception"
    table_code: str = Field(min_length=2, max_length=24)
    label: str = Field(min_length=2, max_length=120)
    row_group: str = Field(default="Middle", max_length=40)
    capacity: int = Field(ge=2, le=30)
    wheelchair_capacity: int = Field(default=0, ge=0, le=10)
    is_priority_zone: bool = False
    is_emergency: bool = False


class TableStatusIn(BaseModel):
    condition_status: TableCondition
    condition_note: str = Field(default="", max_length=300)


class EmergencyActionIn(BaseModel):
    event_type: EventType = "reception"
    action: Literal["approve", "reject", "approve_damage_plan"] = "approve"
    table_id: int | None = Field(default=None, ge=1)
    request_id: int | None = Field(default=None, ge=1)
    report_id: int | None = Field(default=None, ge=1)


class GiftIn(BaseModel):
    title: str = Field(min_length=2, max_length=140)
    category: str = Field(default="Home Appliances", max_length=64)
    description: str = Field(default="", max_length=500)
    optional_link: str = Field(default="", max_length=500)
    s3_image_key: str | None = Field(default=None, max_length=300)

    @field_validator("optional_link")
    @classmethod
    def check_url(cls, v: str) -> str:
        c = v.strip()
        if c and not URL_RE.match(c):
            raise ValueError("Optional link must start with http:// or https://")
        return c


class GiftUploadPresignIn(BaseModel):
    filename: str = Field(min_length=3, max_length=120)
    content_type: Literal["image/png", "image/jpeg", "image/webp", "image/gif"]
    file_size_bytes: int = Field(ge=1, le=2 * 1024 * 1024)


class AnnouncementIn(BaseModel):
    event_type: Literal["reception", "marriage", "both"] = "marriage"
    title: str = Field(min_length=3, max_length=140)
    body: str = Field(min_length=5, max_length=800)


class BedrockAdviceIn(BaseModel):
    event_type: EventType = "reception"
    focus: Literal["seating", "gifts", "emergency", "damage"] = "seating"
    question: str = Field(default="", max_length=400)
