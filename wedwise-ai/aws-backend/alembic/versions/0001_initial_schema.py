"""Initial normalized relational schema for WedWise AI (RDS PostgreSQL & dev SQLite).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-20
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organisers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("cognito_sub", sa.String(128), nullable=False, unique=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(190), nullable=False, unique=True),
        sa.Column("phone", sa.String(32), nullable=False),
        sa.Column("dev_password_hash", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_organisers_cognito_sub", "organisers", ["cognito_sub"], unique=True)
    op.create_index("ix_organisers_email", "organisers", ["email"], unique=True)

    op.create_table(
        "wedding_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("organiser_id", sa.Integer(), sa.ForeignKey("organisers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("wedding_code", sa.String(32), nullable=False, unique=True),
        sa.Column("wedding_name", sa.String(160), nullable=False),
        sa.Column("couple_names", sa.String(160), nullable=False),
        sa.Column("wedding_date", sa.String(20), nullable=False),
        sa.Column("marriage_time", sa.String(20), nullable=False, server_default="09:30"),
        sa.Column("marriage_venue", sa.Text(), nullable=False),
        sa.Column("reception_date", sa.String(20), nullable=False),
        sa.Column("reception_time", sa.String(20), nullable=False, server_default="19:00"),
        sa.Column("reception_venue", sa.Text(), nullable=False),
        sa.Column("total_capacity", sa.Integer(), nullable=False),
        sa.Column("normal_tables_count", sa.Integer(), nullable=False, server_default="6"),
        sa.Column("seats_per_table", sa.Integer(), nullable=False, server_default="8"),
        sa.Column("wheelchair_spaces", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("emergency_tables_count", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("gift_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_wedding_events_organiser_id", "wedding_events", ["organiser_id"])
    op.create_index("ix_wedding_events_wedding_code", "wedding_events", ["wedding_code"], unique=True)

    op.create_table(
        "guest_groups",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("seating_preference", sa.String(240), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("wedding_id", "name", name="uq_guest_group_wedding_name"),
    )
    op.create_index("ix_guest_groups_wedding_id", "guest_groups", ["wedding_id"])

    op.create_table(
        "guest_accounts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cognito_sub", sa.String(128), nullable=False, unique=True),
        sa.Column("auth_email", sa.String(190), nullable=False, unique=True),
        sa.Column("phone", sa.String(32), nullable=False),
        sa.Column("dev_password_hash", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("wedding_id", "phone", name="uq_guest_account_wedding_phone"),
    )
    op.create_index("ix_guest_accounts_wedding_id", "guest_accounts", ["wedding_id"])
    op.create_index("ix_guest_accounts_cognito_sub", "guest_accounts", ["cognito_sub"], unique=True)

    op.create_table(
        "guest_registrations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("guest_account_id", sa.Integer(), sa.ForeignKey("guest_accounts.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("group_id", sa.Integer(), sa.ForeignKey("guest_groups.id", ondelete="SET NULL"), nullable=True),
        sa.Column("registration_id", sa.String(32), nullable=False, unique=True),
        sa.Column("invitation_id", sa.String(48), nullable=False),
        sa.Column("full_name", sa.String(140), nullable=False),
        sa.Column("phone", sa.String(32), nullable=False),
        sa.Column("attending_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("family_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("family_seating_pref", sa.String(240), nullable=False, server_default=""),
        sa.Column("food_preference", sa.String(80), nullable=False, server_default="Vegetarian"),
        sa.Column("priority_seating", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_walk_in", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("cancelled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("wedding_id", "invitation_id", name="uq_guest_reg_wedding_inv"),
        sa.CheckConstraint("attending_count >= 1 AND attending_count <= 20", name="ck_guest_attending_bounds"),
        sa.CheckConstraint("family_count >= 0 AND family_count <= 19", name="ck_guest_family_bounds"),
    )
    op.create_index("ix_guest_registrations_wedding_id", "guest_registrations", ["wedding_id"])
    op.create_index("ix_guest_registrations_registration_id", "guest_registrations", ["registration_id"], unique=True)

    op.create_table(
        "accessibility_requirements",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("guest_id", sa.Integer(), sa.ForeignKey("guest_registrations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("has_wheelchair", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("wheelchair_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("assistance_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accessible_guest_names", sa.Text(), nullable=False, server_default=""),
        sa.Column("accessibility_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("wheelchair_count >= 0", name="ck_wc_count_nonneg"),
        sa.CheckConstraint("assistance_count >= 0", name="ck_assist_count_nonneg"),
    )

    op.create_table(
        "tables",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(16), nullable=False),
        sa.Column("table_code", sa.String(24), nullable=False),
        sa.Column("label", sa.String(120), nullable=False),
        sa.Column("row_group", sa.String(40), nullable=False, server_default="Middle"),
        sa.Column("pos_x", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pos_y", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("wheelchair_capacity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_priority_zone", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_emergency", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("emergency_approved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("condition_status", sa.String(24), nullable=False, server_default="Available"),
        sa.Column("condition_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("wedding_id", "event_type", "table_code", name="uq_table_wedding_event_code"),
        sa.CheckConstraint("event_type IN ('reception', 'marriage')", name="ck_table_event_type"),
        sa.CheckConstraint("capacity > 0 AND capacity <= 30", name="ck_table_capacity"),
        sa.CheckConstraint("wheelchair_capacity >= 0 AND wheelchair_capacity <= capacity", name="ck_table_wc_cap"),
        sa.CheckConstraint(
            "condition_status IN ('Available', 'Occupied', 'Damaged', 'Under Maintenance', 'Unavailable')",
            name="ck_table_condition",
        ),
    )
    op.create_index("ix_tables_wedding_event", "tables", ["wedding_id", "event_type"])

    # Dedicated SQL views exposing reception_tables & marriage_tables explicitly
    op.execute("CREATE VIEW reception_tables AS SELECT * FROM tables WHERE event_type = 'reception'")
    op.execute("CREATE VIEW marriage_tables AS SELECT * FROM tables WHERE event_type = 'marriage'")

    op.create_table(
        "seats",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("table_id", sa.Integer(), sa.ForeignKey("tables.id", ondelete="CASCADE"), nullable=False),
        sa.Column("seat_number", sa.Integer(), nullable=False),
        sa.Column("is_wheelchair_reserved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_priority_seat", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("table_id", "seat_number", name="uq_seat_table_number"),
        sa.CheckConstraint("seat_number >= 1", name="ck_seat_number_pos"),
    )
    op.create_index("ix_seats_table_id", "seats", ["table_id"])

    op.create_table(
        "seating_assignments",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(16), nullable=False),
        sa.Column("table_id", sa.Integer(), sa.ForeignKey("tables.id", ondelete="CASCADE"), nullable=False),
        sa.Column("seat_id", sa.Integer(), sa.ForeignKey("seats.id", ondelete="CASCADE"), nullable=False),
        sa.Column("guest_id", sa.Integer(), sa.ForeignKey("guest_registrations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("seat_number", sa.Integer(), nullable=False),
        sa.Column("is_wheelchair_seat", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_priority_seat", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("assigned_by", sa.String(32), nullable=False, server_default="AI-Deterministic"),
        sa.Column("note", sa.String(300), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("seat_id", name="uq_assignment_seat_id"),
        sa.UniqueConstraint("table_id", "seat_number", name="uq_assignment_table_seat"),
        sa.CheckConstraint("event_type IN ('reception', 'marriage')", name="ck_assignment_event_type"),
    )
    op.create_index("ix_assignments_wedding_event", "seating_assignments", ["wedding_id", "event_type"])
    op.create_index("ix_seating_assignments_guest_id", "seating_assignments", ["guest_id"])

    op.create_table(
        "attendance_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("guest_id", sa.Integer(), sa.ForeignKey("guest_registrations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="Registered"),
        sa.Column("checked_in_method", sa.String(24), nullable=False, server_default=""),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("guest_id", "event_type", name="uq_attendance_guest_event"),
        sa.CheckConstraint("event_type IN ('reception', 'marriage')", name="ck_attendance_event_type"),
        sa.CheckConstraint("status IN ('Registered', 'Arrived', 'Cancelled')", name="ck_attendance_status"),
    )
    op.create_index("ix_attendance_records_wedding_id", "attendance_records", ["wedding_id"])

    op.create_table(
        "qr_registration_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("guest_id", sa.Integer(), sa.ForeignKey("guest_registrations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("qr_token", sa.String(64), nullable=False, unique=True),
        sa.Column("s3_key", sa.String(300), nullable=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_scanned_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_qr_registration_records_wedding_id", "qr_registration_records", ["wedding_id"])
    op.create_index("ix_qr_registration_records_qr_token", "qr_registration_records", ["qr_token"], unique=True)

    op.create_table(
        "gift_preferences",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(140), nullable=False),
        sa.Column("category", sa.String(64), nullable=False, server_default="Home Appliances"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("optional_link", sa.String(500), nullable=False, server_default=""),
        sa.Column("s3_image_key", sa.String(300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_gift_preferences_wedding_id", "gift_preferences", ["wedding_id"])

    op.create_table(
        "table_condition_reports",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(16), nullable=False),
        sa.Column("table_id", sa.Integer(), sa.ForeignKey("tables.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reported_condition", sa.String(24), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False, server_default="High"),
        sa.Column("affected_guests_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("issue_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("proposed_plan_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(16), nullable=False, server_default="Open"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("event_type IN ('reception', 'marriage')", name="ck_tcr_event_type"),
        sa.CheckConstraint("status IN ('Open', 'Resolved', 'Dismissed')", name="ck_tcr_status"),
    )
    op.create_index("ix_table_condition_reports_wedding_id", "table_condition_reports", ["wedding_id"])

    op.create_table(
        "emergency_requests",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(16), nullable=False),
        sa.Column("table_id", sa.Integer(), sa.ForeignKey("tables.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requested_reason", sa.Text(), nullable=False),
        sa.Column("extra_guests_detected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(16), nullable=False, server_default="Pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("event_type IN ('reception', 'marriage')", name="ck_emr_event_type"),
        sa.CheckConstraint("status IN ('Pending', 'Approved', 'Rejected')", name="ck_emr_status"),
    )
    op.create_index("ix_emergency_requests_wedding_id", "emergency_requests", ["wedding_id"])

    op.create_table(
        "seating_change_history",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(16), nullable=False, server_default="reception"),
        sa.Column("actor_role", sa.String(24), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("details", sa.String(500), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_seating_change_history_wedding_id", "seating_change_history", ["wedding_id"])

    op.create_table(
        "announcements",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("wedding_id", sa.Integer(), sa.ForeignKey("wedding_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(16), nullable=False, server_default="marriage"),
        sa.Column("title", sa.String(140), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("event_type IN ('reception', 'marriage', 'both')", name="ck_ann_event_type"),
    )
    op.create_index("ix_announcements_wedding_id", "announcements", ["wedding_id"])


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS marriage_tables")
    op.execute("DROP VIEW IF EXISTS reception_tables")
    for tbl in (
        "announcements",
        "seating_change_history",
        "emergency_requests",
        "table_condition_reports",
        "gift_preferences",
        "qr_registration_records",
        "attendance_records",
        "seating_assignments",
        "seats",
        "tables",
        "accessibility_requirements",
        "guest_registrations",
        "guest_accounts",
        "guest_groups",
        "wedding_events",
        "organisers",
    ):
        op.drop_table(tbl)
