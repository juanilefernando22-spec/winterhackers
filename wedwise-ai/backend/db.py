"""WedWise AI - SQLite relational database schema and helpers.
Designed to mirror a normalized PostgreSQL/Firestore schema with strict foreign
keys, unique constraints, and separate Reception vs Marriage seating inventories.
"""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import DATA_DIR, SQLITE_PATH, UPLOAD_DIR


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)


def connect() -> sqlite3.Connection:
    ensure_dirs()
    conn = sqlite3.connect(str(SQLITE_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def get_db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS organisers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    phone TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS weddings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    organiser_id INTEGER NOT NULL,
    wedding_code TEXT NOT NULL UNIQUE,
    wedding_name TEXT NOT NULL,
    couple_names TEXT NOT NULL,
    wedding_date TEXT NOT NULL,
    marriage_time TEXT NOT NULL DEFAULT '09:30',
    marriage_venue TEXT NOT NULL,
    reception_date TEXT NOT NULL,
    reception_time TEXT NOT NULL DEFAULT '19:00',
    reception_venue TEXT NOT NULL,
    total_capacity INTEGER NOT NULL,
    normal_tables_count INTEGER NOT NULL,
    seats_per_table INTEGER NOT NULL,
    wheelchair_spaces INTEGER NOT NULL DEFAULT 0,
    emergency_tables_count INTEGER NOT NULL DEFAULT 0,
    emergency_seats_count INTEGER NOT NULL DEFAULT 0,
    marriage_tables_count INTEGER NOT NULL DEFAULT 8,
    marriage_seats_per_table INTEGER NOT NULL DEFAULT 8,
    marriage_wheelchair_spaces INTEGER NOT NULL DEFAULT 4,
    gift_notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (organiser_id) REFERENCES organisers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tables_inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wedding_id INTEGER NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('reception', 'marriage')),
    table_code TEXT NOT NULL,
    label TEXT NOT NULL,
    row_group TEXT NOT NULL DEFAULT 'Middle',
    pos_x INTEGER NOT NULL DEFAULT 0,
    pos_y INTEGER NOT NULL DEFAULT 0,
    capacity INTEGER NOT NULL,
    wheelchair_capacity INTEGER NOT NULL DEFAULT 0,
    is_priority_zone INTEGER NOT NULL DEFAULT 0,
    is_emergency INTEGER NOT NULL DEFAULT 0,
    emergency_approved INTEGER NOT NULL DEFAULT 0,
    condition_status TEXT NOT NULL DEFAULT 'Available'
        CHECK (condition_status IN ('Available', 'Occupied', 'Damaged', 'Under Maintenance', 'Unavailable')),
    condition_note TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL,
    FOREIGN KEY (wedding_id) REFERENCES weddings(id) ON DELETE CASCADE,
    UNIQUE (wedding_id, event_type, table_code)
);

CREATE TABLE IF NOT EXISTS guests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wedding_id INTEGER NOT NULL,
    registration_id TEXT NOT NULL UNIQUE,
    qr_token TEXT NOT NULL UNIQUE,
    invitation_id TEXT NOT NULL,
    full_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    attending_count INTEGER NOT NULL DEFAULT 1,
    family_count INTEGER NOT NULL DEFAULT 0,
    group_name TEXT NOT NULL DEFAULT '',
    family_seating_pref TEXT NOT NULL DEFAULT '',
    has_wheelchair INTEGER NOT NULL DEFAULT 0,
    wheelchair_count INTEGER NOT NULL DEFAULT 0,
    assistance_count INTEGER NOT NULL DEFAULT 0,
    accessible_guest_names TEXT NOT NULL DEFAULT '',
    accessibility_notes TEXT NOT NULL DEFAULT '',
    food_preference TEXT NOT NULL DEFAULT 'Vegetarian',
    priority_seating INTEGER NOT NULL DEFAULT 0,
    is_walk_in INTEGER NOT NULL DEFAULT 0,
    cancelled INTEGER NOT NULL DEFAULT 0,
    reception_status TEXT NOT NULL DEFAULT 'Registered' CHECK (reception_status IN ('Registered', 'Arrived', 'Cancelled')),
    reception_checked_in_at TEXT,
    marriage_status TEXT NOT NULL DEFAULT 'Registered' CHECK (marriage_status IN ('Registered', 'Arrived', 'Cancelled')),
    marriage_checked_in_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (wedding_id) REFERENCES weddings(id) ON DELETE CASCADE,
    UNIQUE (wedding_id, invitation_id),
    UNIQUE (wedding_id, phone)
);

CREATE TABLE IF NOT EXISTS seat_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wedding_id INTEGER NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('reception', 'marriage')),
    table_id INTEGER NOT NULL,
    guest_id INTEGER NOT NULL,
    seat_number INTEGER NOT NULL,
    is_wheelchair_seat INTEGER NOT NULL DEFAULT 0,
    is_priority_seat INTEGER NOT NULL DEFAULT 0,
    assigned_by TEXT NOT NULL DEFAULT 'AI',
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (wedding_id) REFERENCES weddings(id) ON DELETE CASCADE,
    FOREIGN KEY (table_id) REFERENCES tables_inventory(id) ON DELETE CASCADE,
    FOREIGN KEY (guest_id) REFERENCES guests(id) ON DELETE CASCADE,
    UNIQUE (table_id, seat_number)
);

CREATE TABLE IF NOT EXISTS emergency_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wedding_id INTEGER NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('reception', 'marriage')),
    table_id INTEGER NOT NULL,
    requested_reason TEXT NOT NULL,
    extra_guests_detected INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Approved', 'Rejected')),
    created_at TEXT NOT NULL,
    resolved_at TEXT,
    FOREIGN KEY (wedding_id) REFERENCES weddings(id) ON DELETE CASCADE,
    FOREIGN KEY (table_id) REFERENCES tables_inventory(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS damage_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wedding_id INTEGER NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('reception', 'marriage')),
    table_id INTEGER NOT NULL,
    severity TEXT NOT NULL DEFAULT 'High',
    affected_guests_count INTEGER NOT NULL DEFAULT 0,
    issue_note TEXT NOT NULL DEFAULT '',
    proposed_plan_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'Resolved', 'Dismissed')),
    created_at TEXT NOT NULL,
    resolved_at TEXT,
    FOREIGN KEY (wedding_id) REFERENCES weddings(id) ON DELETE CASCADE,
    FOREIGN KEY (table_id) REFERENCES tables_inventory(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS gift_preferences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wedding_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Home Appliances',
    description TEXT NOT NULL DEFAULT '',
    optional_link TEXT NOT NULL DEFAULT '',
    image_filename TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (wedding_id) REFERENCES weddings(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS announcements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wedding_id INTEGER NOT NULL,
    event_type TEXT NOT NULL DEFAULT 'marriage' CHECK (event_type IN ('reception', 'marriage', 'both')),
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (wedding_id) REFERENCES weddings(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS seating_audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wedding_id INTEGER NOT NULL,
    event_type TEXT NOT NULL DEFAULT 'reception',
    actor_role TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (wedding_id) REFERENCES weddings(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    role TEXT NOT NULL CHECK (role IN ('organiser', 'guest')),
    user_id INTEGER NOT NULL,
    wedding_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tables_wedding_event ON tables_inventory(wedding_id, event_type);
CREATE INDEX IF NOT EXISTS idx_guests_wedding ON guests(wedding_id);
CREATE INDEX IF NOT EXISTS idx_assignments_wedding_event ON seat_assignments(wedding_id, event_type);
CREATE INDEX IF NOT EXISTS idx_assignments_guest ON seat_assignments(guest_id);
CREATE INDEX IF NOT EXISTS idx_audit_wedding ON seating_audit_logs(wedding_id);
CREATE INDEX IF NOT EXISTS idx_sessions_expiry ON sessions(expires_at);
"""


def init_db() -> None:
    ensure_dirs()
    with get_db() as conn:
        conn.executescript(SCHEMA_SQL)


def log_audit(conn: sqlite3.Connection, wedding_id: int, actor_role: str, action: str, details: str = "", event_type: str = "reception") -> None:
    conn.execute(
        """
        INSERT INTO seating_audit_logs (wedding_id, event_type, actor_role, action, details, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (wedding_id, event_type, actor_role, action, details[:500], utc_now_iso()),
    )
