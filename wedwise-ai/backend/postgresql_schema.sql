-- WedWise AI – Production PostgreSQL 15+ Relational Schema
-- Mirrors backend/db.py with normalized relationships and strict constraints.

CREATE TABLE organisers (
  id BIGSERIAL PRIMARY KEY,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(190) NOT NULL UNIQUE,
  phone VARCHAR(30) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE weddings (
  id BIGSERIAL PRIMARY KEY,
  organiser_id BIGINT NOT NULL REFERENCES organisers(id) ON DELETE CASCADE,
  wedding_code VARCHAR(32) NOT NULL UNIQUE,
  wedding_name VARCHAR(150) NOT NULL,
  couple_names VARCHAR(150) NOT NULL,
  wedding_date DATE NOT NULL,
  marriage_time VARCHAR(20) NOT NULL DEFAULT '09:30',
  marriage_venue TEXT NOT NULL,
  reception_date DATE NOT NULL,
  reception_time VARCHAR(20) NOT NULL DEFAULT '19:00',
  reception_venue TEXT NOT NULL,
  total_capacity INT NOT NULL CHECK (total_capacity > 0),
  normal_tables_count INT NOT NULL,
  seats_per_table INT NOT NULL,
  wheelchair_spaces INT NOT NULL DEFAULT 0,
  emergency_tables_count INT NOT NULL DEFAULT 0,
  gift_notes TEXT DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE tables_inventory (
  id BIGSERIAL PRIMARY KEY,
  wedding_id BIGINT NOT NULL REFERENCES weddings(id) ON DELETE CASCADE,
  event_type VARCHAR(16) NOT NULL CHECK (event_type IN ('reception', 'marriage')),
  table_code VARCHAR(24) NOT NULL,
  label VARCHAR(120) NOT NULL,
  row_group VARCHAR(40) NOT NULL DEFAULT 'Middle',
  capacity INT NOT NULL CHECK (capacity > 0),
  wheelchair_capacity INT NOT NULL DEFAULT 0,
  is_priority_zone BOOLEAN NOT NULL DEFAULT FALSE,
  is_emergency BOOLEAN NOT NULL DEFAULT FALSE,
  emergency_approved BOOLEAN NOT NULL DEFAULT FALSE,
  condition_status VARCHAR(24) NOT NULL DEFAULT 'Available'
    CHECK (condition_status IN ('Available', 'Occupied', 'Damaged', 'Under Maintenance', 'Unavailable')),
  UNIQUE (wedding_id, event_type, table_code)
);

CREATE TABLE guests (
  id BIGSERIAL PRIMARY KEY,
  wedding_id BIGINT NOT NULL REFERENCES weddings(id) ON DELETE CASCADE,
  registration_id VARCHAR(32) NOT NULL UNIQUE,
  qr_token VARCHAR(64) NOT NULL UNIQUE,
  invitation_id VARCHAR(48) NOT NULL,
  full_name VARCHAR(120) NOT NULL,
  phone VARCHAR(30) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  attending_count INT NOT NULL DEFAULT 1 CHECK (attending_count >= 1),
  family_count INT NOT NULL DEFAULT 0,
  group_name VARCHAR(100) DEFAULT '',
  has_wheelchair BOOLEAN NOT NULL DEFAULT FALSE,
  wheelchair_count INT NOT NULL DEFAULT 0,
  assistance_count INT NOT NULL DEFAULT 0,
  accessible_guest_names TEXT DEFAULT '',
  accessibility_notes TEXT DEFAULT '',
  food_preference VARCHAR(60) DEFAULT 'Vegetarian',
  priority_seating BOOLEAN NOT NULL DEFAULT FALSE,
  is_walk_in BOOLEAN NOT NULL DEFAULT FALSE,
  cancelled BOOLEAN NOT NULL DEFAULT FALSE,
  reception_status VARCHAR(16) NOT NULL DEFAULT 'Registered',
  marriage_status VARCHAR(16) NOT NULL DEFAULT 'Registered',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (wedding_id, invitation_id),
  UNIQUE (wedding_id, phone)
);

CREATE TABLE seat_assignments (
  id BIGSERIAL PRIMARY KEY,
  wedding_id BIGINT NOT NULL REFERENCES weddings(id) ON DELETE CASCADE,
  event_type VARCHAR(16) NOT NULL CHECK (event_type IN ('reception', 'marriage')),
  table_id BIGINT NOT NULL REFERENCES tables_inventory(id) ON DELETE CASCADE,
  guest_id BIGINT NOT NULL REFERENCES guests(id) ON DELETE CASCADE,
  seat_number INT NOT NULL,
  is_wheelchair_seat BOOLEAN NOT NULL DEFAULT FALSE,
  is_priority_seat BOOLEAN NOT NULL DEFAULT FALSE,
  assigned_by VARCHAR(32) NOT NULL DEFAULT 'AI',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (table_id, seat_number)
);
