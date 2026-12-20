"""Normalized SQLAlchemy 2.0 relational models for WedWise AI (Amazon RDS PostgreSQL).

Covers all 15 required tables:
  1. organisers
  2. wedding_events
  3. guest_groups
  4. guest_accounts
  5. guest_registrations
  6. accessibility_requirements
  7. tables  (plus PostgreSQL views `reception_tables` and `marriage_tables`)
  8. seats
  9. seating_assignments (UNIQUE table_id+seat_number and UNIQUE seat_id)
 10. attendance_records
 11. qr_registration_records
 12. gift_preferences
 13. table_condition_reports
 14. seating_change_history
 15. announcements
Plus `emergency_requests` for organiser-gated overflow activation.
"""
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Organiser(Base):
    __tablename__ = "organisers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cognito_sub: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(190), unique=True, nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    # Used ONLY when DEV_LOCAL_AUTH=true & ENVIRONMENT=development; NULL for Cognito accounts!
    dev_password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    weddings: Mapped[list["WeddingEvent"]] = relationship(back_populates="organiser", cascade="all, delete-orphan")


class WeddingEvent(Base):
    __tablename__ = "wedding_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    organiser_id: Mapped[int] = mapped_column(ForeignKey("organisers.id", ondelete="CASCADE"), nullable=False, index=True)
    wedding_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    wedding_name: Mapped[str] = mapped_column(String(160), nullable=False)
    couple_names: Mapped[str] = mapped_column(String(160), nullable=False)
    wedding_date: Mapped[str] = mapped_column(String(20), nullable=False)
    marriage_time: Mapped[str] = mapped_column(String(20), default="09:30", nullable=False)
    marriage_venue: Mapped[str] = mapped_column(Text, nullable=False)
    reception_date: Mapped[str] = mapped_column(String(20), nullable=False)
    reception_time: Mapped[str] = mapped_column(String(20), default="19:00", nullable=False)
    reception_venue: Mapped[str] = mapped_column(Text, nullable=False)
    total_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    normal_tables_count: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    seats_per_table: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    wheelchair_spaces: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    emergency_tables_count: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    gift_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    organiser: Mapped[Organiser] = relationship(back_populates="weddings")


class GuestGroup(Base):
    __tablename__ = "guest_groups"
    __table_args__ = (UniqueConstraint("wedding_id", "name", name="uq_guest_group_wedding_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    seating_preference: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class GuestAccount(Base):
    __tablename__ = "guest_accounts"
    __table_args__ = (UniqueConstraint("wedding_id", "phone", name="uq_guest_account_wedding_phone"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    cognito_sub: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    auth_email: Mapped[str] = mapped_column(String(190), unique=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    # Used ONLY when DEV_LOCAL_AUTH=true & ENVIRONMENT=development; NULL for Cognito accounts!
    dev_password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class GuestRegistration(Base):
    __tablename__ = "guest_registrations"
    __table_args__ = (
        UniqueConstraint("wedding_id", "invitation_id", name="uq_guest_reg_wedding_inv"),
        CheckConstraint("attending_count >= 1 AND attending_count <= 20", name="ck_guest_attending_bounds"),
        CheckConstraint("family_count >= 0 AND family_count <= 19", name="ck_guest_family_bounds"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    guest_account_id: Mapped[int] = mapped_column(ForeignKey("guest_accounts.id", ondelete="CASCADE"), unique=True, nullable=False)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("guest_groups.id", ondelete="SET NULL"), nullable=True)
    registration_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    invitation_id: Mapped[str] = mapped_column(String(48), nullable=False)
    full_name: Mapped[str] = mapped_column(String(140), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    attending_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    family_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    family_seating_pref: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    food_preference: Mapped[str] = mapped_column(String(80), default="Vegetarian", nullable=False)
    priority_seating: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_walk_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cancelled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    accessibility: Mapped["AccessibilityRequirement | None"] = relationship(back_populates="guest", uselist=False, cascade="all, delete-orphan")
    qr_record: Mapped["QrRegistrationRecord | None"] = relationship(back_populates="guest", uselist=False, cascade="all, delete-orphan")
    group: Mapped[GuestGroup | None] = relationship()


class AccessibilityRequirement(Base):
    __tablename__ = "accessibility_requirements"
    __table_args__ = (
        CheckConstraint("wheelchair_count >= 0", name="ck_wc_count_nonneg"),
        CheckConstraint("assistance_count >= 0", name="ck_assist_count_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guest_id: Mapped[int] = mapped_column(ForeignKey("guest_registrations.id", ondelete="CASCADE"), unique=True, nullable=False)
    has_wheelchair: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    wheelchair_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    assistance_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accessible_guest_names: Mapped[str] = mapped_column(Text, default="", nullable=False)
    accessibility_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    guest: Mapped[GuestRegistration] = relationship(back_populates="accessibility")


class EventTable(Base):
    __tablename__ = "tables"
    __table_args__ = (
        UniqueConstraint("wedding_id", "event_type", "table_code", name="uq_table_wedding_event_code"),
        CheckConstraint("event_type IN ('reception', 'marriage')", name="ck_table_event_type"),
        CheckConstraint("capacity > 0 AND capacity <= 30", name="ck_table_capacity"),
        CheckConstraint("wheelchair_capacity >= 0 AND wheelchair_capacity <= capacity", name="ck_table_wc_cap"),
        CheckConstraint(
            "condition_status IN ('Available', 'Occupied', 'Damaged', 'Under Maintenance', 'Unavailable')",
            name="ck_table_condition",
        ),
        Index("ix_tables_wedding_event", "wedding_id", "event_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)
    table_code: Mapped[str] = mapped_column(String(24), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    row_group: Mapped[str] = mapped_column(String(40), default="Middle", nullable=False)
    pos_x: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pos_y: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    wheelchair_capacity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_priority_zone: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_emergency: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    emergency_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    condition_status: Mapped[str] = mapped_column(String(24), default="Available", nullable=False)
    condition_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    seats: Mapped[list["Seat"]] = relationship(back_populates="table", cascade="all, delete-orphan")


class Seat(Base):
    __tablename__ = "seats"
    __table_args__ = (
        UniqueConstraint("table_id", "seat_number", name="uq_seat_table_number"),
        CheckConstraint("seat_number >= 1", name="ck_seat_number_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    table_id: Mapped[int] = mapped_column(ForeignKey("tables.id", ondelete="CASCADE"), nullable=False, index=True)
    seat_number: Mapped[int] = mapped_column(Integer, nullable=False)
    is_wheelchair_reserved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_priority_seat: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    table: Mapped[EventTable] = relationship(back_populates="seats")


class SeatingAssignment(Base):
    __tablename__ = "seating_assignments"
    __table_args__ = (
        UniqueConstraint("seat_id", name="uq_assignment_seat_id"),
        UniqueConstraint("table_id", "seat_number", name="uq_assignment_table_seat"),
        CheckConstraint("event_type IN ('reception', 'marriage')", name="ck_assignment_event_type"),
        Index("ix_assignments_wedding_event", "wedding_id", "event_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)
    table_id: Mapped[int] = mapped_column(ForeignKey("tables.id", ondelete="CASCADE"), nullable=False)
    seat_id: Mapped[int] = mapped_column(ForeignKey("seats.id", ondelete="CASCADE"), nullable=False)
    guest_id: Mapped[int] = mapped_column(ForeignKey("guest_registrations.id", ondelete="CASCADE"), nullable=False, index=True)
    seat_number: Mapped[int] = mapped_column(Integer, nullable=False)
    is_wheelchair_seat: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_priority_seat: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    assigned_by: Mapped[str] = mapped_column(String(32), default="AI-Deterministic", nullable=False)
    note: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("guest_id", "event_type", name="uq_attendance_guest_event"),
        CheckConstraint("event_type IN ('reception', 'marriage')", name="ck_attendance_event_type"),
        CheckConstraint("status IN ('Registered', 'Arrived', 'Cancelled')", name="ck_attendance_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    guest_id: Mapped[int] = mapped_column(ForeignKey("guest_registrations.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="Registered", nullable=False)
    checked_in_method: Mapped[str] = mapped_column(String(24), default="", nullable=False)
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class QrRegistrationRecord(Base):
    __tablename__ = "qr_registration_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    guest_id: Mapped[int] = mapped_column(ForeignKey("guest_registrations.id", ondelete="CASCADE"), unique=True, nullable=False)
    qr_token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    s3_key: Mapped[str | None] = mapped_column(String(300), nullable=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    guest: Mapped[GuestRegistration] = relationship(back_populates="qr_record")


class GiftPreference(Base):
    __tablename__ = "gift_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="Home Appliances", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    optional_link: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    s3_image_key: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class TableConditionReport(Base):
    __tablename__ = "table_condition_reports"
    __table_args__ = (
        CheckConstraint("event_type IN ('reception', 'marriage')", name="ck_tcr_event_type"),
        CheckConstraint("status IN ('Open', 'Resolved', 'Dismissed')", name="ck_tcr_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)
    table_id: Mapped[int] = mapped_column(ForeignKey("tables.id", ondelete="CASCADE"), nullable=False)
    reported_condition: Mapped[str] = mapped_column(String(24), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="High", nullable=False)
    affected_guests_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    issue_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    proposed_plan_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="Open", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EmergencyRequest(Base):
    __tablename__ = "emergency_requests"
    __table_args__ = (
        CheckConstraint("event_type IN ('reception', 'marriage')", name="ck_emr_event_type"),
        CheckConstraint("status IN ('Pending', 'Approved', 'Rejected')", name="ck_emr_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)
    table_id: Mapped[int] = mapped_column(ForeignKey("tables.id", ondelete="CASCADE"), nullable=False)
    requested_reason: Mapped[str] = mapped_column(Text, nullable=False)
    extra_guests_detected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="Pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SeatingChangeHistory(Base):
    __tablename__ = "seating_change_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(16), default="reception", nullable=False)
    actor_role: Mapped[str] = mapped_column(String(24), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Announcement(Base):
    __tablename__ = "announcements"
    __table_args__ = (CheckConstraint("event_type IN ('reception', 'marriage', 'both')", name="ck_ann_event_type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    wedding_id: Mapped[int] = mapped_column(ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(16), default="marriage", nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
