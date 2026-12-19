from __future__ import annotations

import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EventSection(str, enum.Enum):
    RECEPTION = "RECEPTION"
    MARRIAGE = "MARRIAGE"


class TableCondition(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    OCCUPIED = "OCCUPIED"
    DAMAGED = "DAMAGED"
    UNDER_MAINTENANCE = "UNDER_MAINTENANCE"
    UNAVAILABLE = "UNAVAILABLE"


class SeatType(str, enum.Enum):
    STANDARD = "STANDARD"
    PRIORITY = "PRIORITY"
    WHEELCHAIR = "WHEELCHAIR"
    EMERGENCY = "EMERGENCY"


class AttendanceStatus(str, enum.Enum):
    EXPECTED = "EXPECTED"
    ARRIVED = "ARRIVED"
    CANCELLED = "CANCELLED"
    WALK_IN = "WALK_IN"


class UserRole(str, enum.Enum):
    ORGANISER = "ORGANISER"
    STAFF = "STAFF"
    GUEST = "GUEST"


class Organiser(Base):
    __tablename__ = "organisers"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, nullable=False, index=True)
    phone = Column(String(40), nullable=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), default=UserRole.ORGANISER.value, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    weddings = relationship("WeddingEvent", back_populates="organiser", cascade="all, delete-orphan")


class WeddingEvent(Base):
    __tablename__ = "wedding_events"

    id = Column(Integer, primary_key=True, index=True)
    organiser_id = Column(Integer, ForeignKey("organisers.id", ondelete="CASCADE"), nullable=False)
    organiser_code = Column(String(32), unique=True, nullable=False, index=True)

    wedding_name = Column(String(180), nullable=False)
    couple_names = Column(String(180), nullable=False)
    wedding_date = Column(String(40), nullable=False)
    wedding_time = Column(String(40), default="10:30 AM", nullable=False)

    # Reception configuration (kept separate from Marriage)
    reception_date = Column(String(40), nullable=False)
    reception_time = Column(String(40), default="6:30 PM", nullable=False)
    reception_venue = Column(String(220), nullable=False)
    reception_address = Column(String(300), default="", nullable=True)
    reception_capacity = Column(Integer, default=120, nullable=False)
    reception_tables_count = Column(Integer, default=12, nullable=False)
    reception_seats_per_table = Column(Integer, default=10, nullable=False)
    reception_wheelchair_spaces = Column(Integer, default=8, nullable=False)
    reception_emergency_tables = Column(Integer, default=2, nullable=False)
    reception_emergency_seats_per_table = Column(Integer, default=8, nullable=False)

    # Marriage configuration (kept separate from Reception)
    marriage_venue = Column(String(220), nullable=False)
    marriage_address = Column(String(300), default="", nullable=True)
    marriage_capacity = Column(Integer, default=120, nullable=False)
    marriage_tables_count = Column(Integer, default=10, nullable=False)
    marriage_seats_per_table = Column(Integer, default=10, nullable=False)
    marriage_wheelchair_spaces = Column(Integer, default=6, nullable=False)
    marriage_emergency_tables = Column(Integer, default=2, nullable=False)
    marriage_emergency_seats_per_table = Column(Integer, default=8, nullable=False)

    theme_note = Column(Text, default="", nullable=True)
    gift_intro_note = Column(
        Text,
        default="Your presence is the greatest gift of all. Should you wish to honour us with a token of love, here are a few optional suggestions.",
        nullable=True,
    )
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    organiser = relationship("Organiser", back_populates="weddings")
    guest_groups = relationship("GuestGroup", back_populates="wedding", cascade="all, delete-orphan")
    guests = relationship("Guest", back_populates="wedding", cascade="all, delete-orphan")
    tables = relationship("VenueTable", back_populates="wedding", cascade="all, delete-orphan")
    gifts = relationship("GiftPreference", back_populates="wedding", cascade="all, delete-orphan")
    announcements = relationship("Announcement", back_populates="wedding", cascade="all, delete-orphan")
    audit_logs = relationship("SeatingAuditLog", back_populates="wedding", cascade="all, delete-orphan")
    emergency_suggestions = relationship("EmergencySuggestion", back_populates="wedding", cascade="all, delete-orphan")


class GuestGroup(Base):
    __tablename__ = "guest_groups"

    id = Column(Integer, primary_key=True, index=True)
    wedding_id = Column(Integer, ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(120), nullable=False)
    side = Column(String(40), default="BOTH", nullable=True)  # BRIDE, GROOM, BOTH
    notes = Column(Text, default="", nullable=True)

    wedding = relationship("WeddingEvent", back_populates="guest_groups")
    guests = relationship("Guest", back_populates="group")


class Guest(Base):
    __tablename__ = "guests"
    __table_args__ = (
        UniqueConstraint("wedding_id", "invitation_id", name="uq_guest_wedding_invitation"),
        UniqueConstraint("wedding_id", "mobile_number", name="uq_guest_wedding_mobile"),
    )

    id = Column(Integer, primary_key=True, index=True)
    wedding_id = Column(Integer, ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    group_id = Column(Integer, ForeignKey("guest_groups.id", ondelete="SET NULL"), nullable=True)

    registration_id = Column(String(48), unique=True, nullable=False, index=True)
    invitation_id = Column(String(64), nullable=False, index=True)
    full_name = Column(String(140), nullable=False)
    mobile_number = Column(String(32), nullable=False, index=True)
    email = Column(String(160), nullable=True)

    attendees_count = Column(Integer, default=1, nullable=False)
    family_members_count = Column(Integer, default=0, nullable=False)
    family_group_name = Column(String(120), default="", nullable=True)
    attending_reception = Column(Boolean, default=True, nullable=False)
    attending_marriage = Column(Boolean, default=True, nullable=False)

    food_preference = Column(String(80), default="No Preference", nullable=True)
    seating_preference = Column(Text, default="", nullable=True)

    is_priority = Column(Boolean, default=False, nullable=False)
    priority_reason = Column(String(200), default="", nullable=True)

    # Reception attendance
    attendance_status = Column(String(32), default=AttendanceStatus.EXPECTED.value, nullable=False)
    checked_in_at = Column(DateTime, nullable=True)
    actual_arrived_count = Column(Integer, default=0, nullable=False)

    # Marriage attendance
    marriage_attendance_status = Column(String(32), default=AttendanceStatus.EXPECTED.value, nullable=False)
    marriage_checked_in_at = Column(DateTime, nullable=True)

    is_walk_in = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, default="", nullable=True)
    qr_token = Column(String(128), unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    wedding = relationship("WeddingEvent", back_populates="guests")
    group = relationship("GuestGroup", back_populates="guests")
    accessibility = relationship(
        "AccessibilityRequirement",
        back_populates="guest",
        uselist=False,
        cascade="all, delete-orphan",
    )
    reservations = relationship("SeatReservation", back_populates="guest", cascade="all, delete-orphan")
    attendance_logs = relationship("AttendanceLog", back_populates="guest", cascade="all, delete-orphan")


class AccessibilityRequirement(Base):
    __tablename__ = "accessibility_requirements"

    id = Column(Integer, primary_key=True, index=True)
    guest_id = Column(Integer, ForeignKey("guests.id", ondelete="CASCADE"), unique=True, nullable=False)
    requires_accessibility = Column(Boolean, default=False, nullable=False)
    wheelchair_users_count = Column(Integer, default=0, nullable=False)
    assistance_needed_count = Column(Integer, default=0, nullable=False)
    affected_guest_names = Column(Text, default="", nullable=True)
    additional_requirements = Column(Text, default="", nullable=True)

    guest = relationship("Guest", back_populates="accessibility")


class VenueTable(Base):
    __tablename__ = "venue_tables"
    __table_args__ = (
        UniqueConstraint("wedding_id", "event_section", "table_code", name="uq_table_wedding_section_code"),
    )

    id = Column(Integer, primary_key=True, index=True)
    wedding_id = Column(Integer, ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    event_section = Column(String(20), default=EventSection.RECEPTION.value, nullable=False, index=True)

    table_number = Column(Integer, nullable=False)
    table_code = Column(String(32), nullable=False)  # e.g., R-T1, R-E1, M-T1
    label = Column(String(80), nullable=False)       # e.g., "Royal Rose Table 1"
    zone = Column(String(60), default="Main Hall", nullable=False)  # Front Row, Entrance Accessible, Main Hall, Garden Wing, Emergency Wing

    capacity = Column(Integer, default=10, nullable=False)
    wheelchair_slots = Column(Integer, default=0, nullable=False)
    is_front_row = Column(Boolean, default=False, nullable=False)
    is_priority_zone = Column(Boolean, default=False, nullable=False)
    is_accessible = Column(Boolean, default=False, nullable=False)
    is_emergency = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)  # Emergency tables can start inactive until approved

    condition = Column(String(32), default=TableCondition.AVAILABLE.value, nullable=False)
    condition_note = Column(Text, default="", nullable=True)

    # Interactive floor plan coordinates (0-1000 x 0-620 canvas)
    pos_x = Column(Float, default=120.0, nullable=False)
    pos_y = Column(Float, default=120.0, nullable=False)
    shape = Column(String(20), default="ROUND", nullable=False)  # ROUND, RECT

    wedding = relationship("WeddingEvent", back_populates="tables")
    seats = relationship("Seat", back_populates="table", cascade="all, delete-orphan")
    reservations = relationship("SeatReservation", back_populates="table", cascade="all, delete-orphan")
    condition_reports = relationship("TableConditionReport", back_populates="table", cascade="all, delete-orphan")


class Seat(Base):
    __tablename__ = "seats"
    __table_args__ = (
        UniqueConstraint("table_id", "seat_number", name="uq_seat_table_number"),
    )

    id = Column(Integer, primary_key=True, index=True)
    table_id = Column(Integer, ForeignKey("venue_tables.id", ondelete="CASCADE"), nullable=False, index=True)
    seat_number = Column(Integer, nullable=False)
    seat_label = Column(String(24), nullable=False)  # e.g., R-T1-S1
    seat_type = Column(String(24), default=SeatType.STANDARD.value, nullable=False)
    is_reserved_wheelchair = Column(Boolean, default=False, nullable=False)
    is_available = Column(Boolean, default=True, nullable=False)

    table = relationship("VenueTable", back_populates="seats")
    reservation = relationship("SeatReservation", back_populates="seat", uselist=False)


class SeatReservation(Base):
    __tablename__ = "seat_reservations"
    __table_args__ = (
        UniqueConstraint("seat_id", name="uq_reservation_single_seat"),
    )

    id = Column(Integer, primary_key=True, index=True)
    wedding_id = Column(Integer, ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    event_section = Column(String(20), default=EventSection.RECEPTION.value, nullable=False, index=True)
    guest_id = Column(Integer, ForeignKey("guests.id", ondelete="CASCADE"), nullable=False, index=True)
    table_id = Column(Integer, ForeignKey("venue_tables.id", ondelete="CASCADE"), nullable=False, index=True)
    seat_id = Column(Integer, ForeignKey("seats.id", ondelete="CASCADE"), nullable=False, unique=True)

    occupant_name = Column(String(120), nullable=False)
    is_wheelchair_seat = Column(Boolean, default=False, nullable=False)
    assigned_by = Column(String(32), default="AI_OR_TOOLS", nullable=False)  # AI_OR_TOOLS, MANUAL, EMERGENCY
    is_locked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    guest = relationship("Guest", back_populates="reservations")
    table = relationship("VenueTable", back_populates="reservations")
    seat = relationship("Seat", back_populates="reservation")


class AttendanceLog(Base):
    __tablename__ = "attendance_logs"

    id = Column(Integer, primary_key=True, index=True)
    wedding_id = Column(Integer, ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False)
    guest_id = Column(Integer, ForeignKey("guests.id", ondelete="CASCADE"), nullable=False)
    event_section = Column(String(20), default=EventSection.RECEPTION.value, nullable=False)
    method = Column(String(32), default="QR_SCAN", nullable=False)  # QR_SCAN, MANUAL_SEARCH, WALK_IN
    arrived_count = Column(Integer, default=1, nullable=False)
    staff_name = Column(String(120), default="Reception Desk", nullable=False)
    notes = Column(Text, default="", nullable=True)
    timestamp = Column(DateTime, default=utcnow, nullable=False)

    guest = relationship("Guest", back_populates="attendance_logs")


class TableConditionReport(Base):
    __tablename__ = "table_condition_reports"

    id = Column(Integer, primary_key=True, index=True)
    wedding_id = Column(Integer, ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False)
    table_id = Column(Integer, ForeignKey("venue_tables.id", ondelete="CASCADE"), nullable=False)
    event_section = Column(String(20), default=EventSection.RECEPTION.value, nullable=False)
    previous_condition = Column(String(32), nullable=False)
    new_condition = Column(String(32), nullable=False)
    reason = Column(Text, default="", nullable=True)
    reported_by = Column(String(120), default="Organiser", nullable=False)
    affected_guests_count = Column(Integer, default=0, nullable=False)
    status = Column(String(32), default="OPEN", nullable=False)  # OPEN, REASSIGNED, RESOLVED
    recommended_plan_json = Column(Text, default="", nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    table = relationship("VenueTable", back_populates="condition_reports")


class EmergencySuggestion(Base):
    __tablename__ = "emergency_suggestions"

    id = Column(Integer, primary_key=True, index=True)
    wedding_id = Column(Integer, ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False)
    event_section = Column(String(20), default=EventSection.RECEPTION.value, nullable=False)
    table_id = Column(Integer, ForeignKey("venue_tables.id", ondelete="CASCADE"), nullable=True)
    overflow_count = Column(Integer, default=0, nullable=False)
    seats_needed = Column(Integer, default=0, nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String(24), default="PENDING", nullable=False)  # PENDING, APPROVED, REJECTED
    created_at = Column(DateTime, default=utcnow, nullable=False)
    decided_at = Column(DateTime, nullable=True)

    wedding = relationship("WeddingEvent", back_populates="emergency_suggestions")


class GiftPreference(Base):
    __tablename__ = "gift_preferences"

    id = Column(Integer, primary_key=True, index=True)
    wedding_id = Column(Integer, ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(160), nullable=False)
    category = Column(String(80), default="Home & Living", nullable=False)
    description = Column(Text, default="", nullable=True)
    estimated_price = Column(String(60), default="", nullable=True)
    external_link = Column(String(500), default="", nullable=True)
    image_url = Column(String(500), default="", nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    wedding = relationship("WeddingEvent", back_populates="gifts")


class Announcement(Base):
    __tablename__ = "announcements"

    id = Column(Integer, primary_key=True, index=True)
    wedding_id = Column(Integer, ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False)
    event_section = Column(String(20), default=EventSection.MARRIAGE.value, nullable=False)
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    priority = Column(String(20), default="INFO", nullable=False)  # INFO, IMPORTANT
    created_at = Column(DateTime, default=utcnow, nullable=False)

    wedding = relationship("WeddingEvent", back_populates="announcements")


class SeatingAuditLog(Base):
    __tablename__ = "seating_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    wedding_id = Column(Integer, ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    event_section = Column(String(20), default=EventSection.RECEPTION.value, nullable=False)
    action = Column(String(80), nullable=False)
    actor = Column(String(120), default="Organiser", nullable=False)
    details = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    wedding = relationship("WeddingEvent", back_populates="audit_logs")
