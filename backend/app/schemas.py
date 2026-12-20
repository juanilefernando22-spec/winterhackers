from __future__ import annotations

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field


# ---------- Auth & Setup ----------
class GiftInput(BaseModel):
    name: str
    category: str = "Home & Living"
    description: str = ""
    estimated_price: str = ""
    external_link: str = ""
    image_url: str = ""


class OrganiserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2)
    email: EmailStr
    phone: str = ""
    password: str = Field(..., min_length=6)

    wedding_name: str = Field(..., min_length=2)
    couple_names: str = Field(..., min_length=2)
    wedding_date: str
    wedding_time: str = "10:30 AM"

    reception_date: str
    reception_time: str = "6:30 PM"
    reception_venue: str
    reception_address: str = ""
    reception_capacity: int = Field(120, ge=10)
    reception_tables_count: int = Field(12, ge=1)
    reception_seats_per_table: int = Field(10, ge=2, le=24)
    reception_wheelchair_spaces: int = Field(6, ge=0)
    reception_emergency_tables: int = Field(2, ge=0)
    reception_emergency_seats_per_table: int = Field(8, ge=2, le=20)

    marriage_venue: str
    marriage_address: str = ""
    marriage_capacity: int = Field(120, ge=10)
    marriage_tables_count: int = Field(10, ge=1)
    marriage_seats_per_table: int = Field(10, ge=2, le=24)
    marriage_wheelchair_spaces: int = Field(6, ge=0)
    marriage_emergency_tables: int = Field(2, ge=0)
    marriage_emergency_seats_per_table: int = Field(8, ge=2, le=20)

    gift_intro_note: str = (
        "Your presence is the greatest gift of all. Should you wish to honour us with a token of love, here are a few optional suggestions."
    )
    gifts: List[GiftInput] = []


class OrganiserLoginRequest(BaseModel):
    email: EmailStr
    password: str
    organiser_code: Optional[str] = None


class GuestRegisterRequest(BaseModel):
    organiser_code: str
    full_name: str = Field(..., min_length=2)
    invitation_id: str = Field(..., min_length=2)
    mobile_number: str = Field(..., min_length=6)
    email: Optional[str] = ""
    attendees_count: int = Field(1, ge=1, le=30)
    family_members_count: int = Field(0, ge=0, le=29)
    family_group_name: str = ""
    attending_reception: bool = True
    attending_marriage: bool = True

    requires_accessibility: bool = False
    wheelchair_users_count: int = Field(0, ge=0, le=10)
    assistance_needed_count: int = Field(0, ge=0, le=10)
    affected_guest_names: str = ""
    additional_requirements: str = ""

    food_preference: str = "Vegetarian"
    seating_preference: str = ""
    notes: str = ""


class GuestLoginRequest(BaseModel):
    organiser_code: str
    invitation_id: Optional[str] = None
    mobile_number: str


# ---------- Wedding ----------
class WeddingUpdateRequest(BaseModel):
    wedding_name: Optional[str] = None
    couple_names: Optional[str] = None
    wedding_date: Optional[str] = None
    wedding_time: Optional[str] = None
    reception_date: Optional[str] = None
    reception_time: Optional[str] = None
    reception_venue: Optional[str] = None
    reception_address: Optional[str] = None
    reception_capacity: Optional[int] = None
    marriage_venue: Optional[str] = None
    marriage_address: Optional[str] = None
    marriage_capacity: Optional[int] = None
    theme_note: Optional[str] = None
    gift_intro_note: Optional[str] = None


class AnnouncementCreate(BaseModel):
    event_section: str = "MARRIAGE"
    title: str
    message: str
    priority: str = "INFO"


# ---------- Guests ----------
class GuestCreateWalkIn(BaseModel):
    full_name: str
    mobile_number: str
    invitation_id: Optional[str] = None
    attendees_count: int = Field(1, ge=1, le=20)
    family_members_count: int = 0
    family_group_name: str = ""
    attending_reception: bool = True
    attending_marriage: bool = False
    requires_accessibility: bool = False
    wheelchair_users_count: int = 0
    assistance_needed_count: int = 0
    affected_guest_names: str = ""
    additional_requirements: str = ""
    food_preference: str = "No Preference"
    seating_preference: str = ""
    is_priority: bool = False
    priority_reason: str = ""
    is_walk_in: bool = True
    auto_check_in: bool = False


class GuestUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    mobile_number: Optional[str] = None
    email: Optional[str] = None
    attendees_count: Optional[int] = Field(None, ge=1, le=30)
    family_members_count: Optional[int] = Field(None, ge=0, le=29)
    family_group_name: Optional[str] = None
    attending_reception: Optional[bool] = None
    attending_marriage: Optional[bool] = None
    food_preference: Optional[str] = None
    seating_preference: Optional[str] = None
    is_priority: Optional[bool] = None
    priority_reason: Optional[str] = None
    attendance_status: Optional[str] = None
    marriage_attendance_status: Optional[str] = None
    notes: Optional[str] = None
    requires_accessibility: Optional[bool] = None
    wheelchair_users_count: Optional[int] = None
    assistance_needed_count: Optional[int] = None
    affected_guest_names: Optional[str] = None
    additional_requirements: Optional[str] = None


class GuestPriorityRequest(BaseModel):
    is_priority: bool
    priority_reason: str = ""


# ---------- Tables ----------
class TableCreateRequest(BaseModel):
    event_section: str = "RECEPTION"
    label: str
    zone: str = "Main Hall"
    capacity: int = Field(10, ge=2, le=24)
    wheelchair_slots: int = Field(0, ge=0, le=6)
    is_front_row: bool = False
    is_priority_zone: bool = False
    is_accessible: bool = False
    is_emergency: bool = False
    shape: str = "ROUND"
    pos_x: float = 160.0
    pos_y: float = 160.0


class TableUpdateRequest(BaseModel):
    label: Optional[str] = None
    zone: Optional[str] = None
    capacity: Optional[int] = Field(None, ge=2, le=24)
    wheelchair_slots: Optional[int] = Field(None, ge=0, le=6)
    is_front_row: Optional[bool] = None
    is_priority_zone: Optional[bool] = None
    is_accessible: Optional[bool] = None
    is_active: Optional[bool] = None
    pos_x: Optional[float] = None
    pos_y: Optional[float] = None
    shape: Optional[str] = None


class TableConditionUpdateRequest(BaseModel):
    condition: str  # AVAILABLE, OCCUPIED, DAMAGED, UNDER_MAINTENANCE, UNAVAILABLE
    reason: str = ""
    reported_by: str = "Organiser"


# ---------- Seating ----------
class RunAllocationRequest(BaseModel):
    event_section: str = "RECEPTION"
    preserve_locked: bool = True
    include_active_emergency: bool = True


class ManualAssignRequest(BaseModel):
    event_section: str = "RECEPTION"
    guest_id: int
    target_table_id: int
    seat_ids: Optional[List[int]] = None
    lock_assignment: bool = True
    override_conflict: bool = False


class MoveGuestRequest(BaseModel):
    event_section: str = "RECEPTION"
    guest_id: int
    from_table_id: int
    to_table_id: int


class ReassignApproveRequest(BaseModel):
    event_section: str = "RECEPTION"
    plan: Optional[List[dict]] = None  # [{guest_id, target_table_id}]


class EmergencyDecisionRequest(BaseModel):
    decision: str  # APPROVED, REJECTED


class CheckInQRRequest(BaseModel):
    qr_data: str
    event_section: str = "RECEPTION"
    actual_arrived_count: Optional[int] = None
    staff_name: str = "Reception Desk"


class CheckInManualRequest(BaseModel):
    guest_id: int
    event_section: str = "RECEPTION"
    actual_arrived_count: Optional[int] = None
    staff_name: str = "Reception Desk"
    notes: str = ""


# ---------- Gifts ----------
class GiftUpdateRequest(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    estimated_price: Optional[str] = None
    external_link: Optional[str] = None
    image_url: Optional[str] = None
