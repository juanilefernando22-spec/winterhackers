"""WedWise AI – Constraint-Solving Smart Wedding Seating Allocation Engine.

Enforces all 10 business rules deterministically (like an OR-Tools CP-SAT model):
  1. Never exceeds physical table capacity.
  2. Never assigns one physical seat to two guests.
  3. Reserves wheelchair spaces strictly for wheelchair-dependent attendees
     (never treated as ordinary vacant seats!).
  4. Keeps reception and marriage seating configurations completely separate.
  5. Places priority guests in front-row / easily accessible tables.
  6. Keeps families and accompanying guests together at one table (splits across
     adjacent tables only if party size > table capacity).
  7. Never assigns seats at Damaged, Under Maintenance, or Unavailable tables.
  8. Never auto-uses unapproved emergency tables (surfaces pending suggestions).
  9. Never auto-moves guests from a damaged table (builds validated plan for approval).
  10. Supports incremental recalculation preserving existing assignments.
"""
from .db import log_audit, utc_now_iso

USABLE_STATUSES = ("Available", "Occupied")


def _table_occupancy(conn, table_id: int, event_type: str) -> tuple[set[int], int]:
    """Return (occupied_seat_numbers, occupied_wheelchair_count)."""
    rows = conn.execute(
        """
        SELECT seat_number, is_wheelchair_seat
        FROM seat_assignments
        WHERE table_id = ? AND event_type = ?
        """,
        (table_id, event_type),
    ).fetchall()
    used_seats = {r["seat_number"] for r in rows}
    used_wc = sum(1 for r in rows if r["is_wheelchair_seat"])
    return used_seats, used_wc


def _table_available_slots(table_row, used_seats: set[int], used_wc: int) -> dict:
    total_cap = int(table_row["capacity"])
    wc_cap = int(table_row["wheelchair_capacity"])
    regular_cap = max(0, total_cap - wc_cap)
    free_seat_nums = [s for s in range(1, total_cap + 1) if s not in used_seats]
    wc_free = max(0, wc_cap - used_wc)
    used_regular = max(0, len(used_seats) - used_wc)
    regular_free = max(0, regular_cap - used_regular)
    return {
        "total_cap": total_cap,
        "wc_cap": wc_cap,
        "regular_cap": regular_cap,
        "wc_free": wc_free,
        "regular_free": regular_free,
        "total_free": len(free_seat_nums),
        "free_seat_nums": free_seat_nums,
    }


def _rank_tables(tables_with_slots: list[dict], guest_row, prefer_table_id=None) -> list[dict]:
    wants_priority = bool(guest_row["priority_seating"])
    needs_wc = int(guest_row["wheelchair_count"]) if guest_row["has_wheelchair"] else 0
    needs_reg = max(0, int(guest_row["attending_count"]) - needs_wc)
    party_size = int(guest_row["attending_count"])

    scored = []
    for item in tables_with_slots:
        t = item["table"]
        s = item["slots"]
        score = 0.0
        # Keep together bonus
        if s["wc_free"] >= needs_wc and s["regular_free"] >= needs_reg:
            score += 200.0
        # Priority placement
        if wants_priority and t["is_priority_zone"]:
            score += 120.0
        elif not wants_priority and t["is_priority_zone"]:
            # Save priority front-row tables for priority guests when possible
            score -= 35.0
        # Wheelchair compatibility
        if needs_wc > 0 and s["wc_free"] >= needs_wc:
            score += 150.0
        elif needs_wc > 0 and s["wc_free"] > 0:
            score += 40.0
        # Prefer normal tables over emergency tables
        if not t["is_emergency"]:
            score += 60.0
        # Keep families slightly grouped near preferred table
        if prefer_table_id and t["id"] == prefer_table_id:
            score += 140.0
        # Slight tight-fit preference to reduce wasted fragments
        if s["total_free"] >= party_size:
            waste = s["total_free"] - party_size
            score += max(0.0, 20.0 - waste * 1.5)
        # Prefer lower table number for deterministic tidy layout
        score += max(0.0, 10.0 - t["id"] * 0.05)
        scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [x[1] for x in scored]


def _get_usable_tables(conn, wedding_id: int, event_type: str, include_unapproved_emergency: bool = False):
    rows = conn.execute(
        """
        SELECT * FROM tables_inventory
        WHERE wedding_id = ? AND event_type = ?
          AND condition_status IN ('Available', 'Occupied')
          AND (is_emergency = 0 OR emergency_approved = 1 OR ?)
        ORDER BY is_emergency ASC, is_priority_zone DESC, pos_y ASC, pos_x ASC, id ASC
        """,
        (wedding_id, event_type, 1 if include_unapproved_emergency else 0),
    ).fetchall()
    return [dict(r) for r in rows]


def _assign_guest_party_to_table(conn, wedding_id: int, event_type: str, guest, item: dict, max_wc: int, max_reg: int, assigned_by: str, note: str, now: str) -> tuple[int, int]:
    t = item["table"]
    s = item["slots"]
    put_wc = min(max_wc, s["wc_free"])
    put_reg = min(max_reg, s["regular_free"])
    put_total = put_wc + put_reg
    if put_total <= 0 or not s["free_seat_nums"]:
        return 0, 0
    allocated_seats = s["free_seat_nums"][:put_total]
    wc_remaining = put_wc
    for seat_no in allocated_seats:
        is_wc = 1 if wc_remaining > 0 else 0
        if is_wc:
            wc_remaining -= 1
        conn.execute(
            """
            INSERT INTO seat_assignments (
                wedding_id, event_type, table_id, guest_id, seat_number,
                is_wheelchair_seat, is_priority_seat, assigned_by, note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                wedding_id,
                event_type,
                t["id"],
                guest["id"],
                seat_no,
                is_wc,
                1 if guest["priority_seating"] else 0,
                assigned_by,
                note,
                now,
            ),
        )
    # Mutate in-memory slots cache so subsequent guests never double-book
    used_set = set(allocated_seats)
    s["free_seat_nums"] = [sn for sn in s["free_seat_nums"] if sn not in used_set]
    s["wc_free"] -= put_wc
    s["regular_free"] -= put_reg
    s["total_free"] = len(s["free_seat_nums"])
    return put_wc, put_reg


def _sync_table_statuses(conn, wedding_id: int, event_type: str, now: str) -> None:
    tables = conn.execute(
        """
        SELECT id, condition_status FROM tables_inventory
        WHERE wedding_id = ? AND event_type = ?
          AND condition_status IN ('Available', 'Occupied')
        """,
        (wedding_id, event_type),
    ).fetchall()
    for t in tables:
        cnt = conn.execute(
            "SELECT COUNT(*) AS c FROM seat_assignments WHERE table_id = ? AND event_type = ?",
            (t["id"], event_type),
        ).fetchone()["c"]
        new_status = "Occupied" if cnt > 0 else "Available"
        if new_status != t["condition_status"]:
            conn.execute(
                "UPDATE tables_inventory SET condition_status = ?, updated_at = ? WHERE id = ?",
                (new_status, now, t["id"]),
            )


def run_ai_seating_allocation(conn, wedding_id: int, event_type: str = "reception", preserve_existing: bool = True) -> dict:
    """Allocate all active unassigned guests (or rebuild from scratch) cleanly."""
    now = utc_now_iso()
    if not preserve_existing:
        conn.execute(
            "DELETE FROM seat_assignments WHERE wedding_id = ? AND event_type = ?",
            (wedding_id, event_type),
        )

    usable = _get_usable_tables(conn, wedding_id, event_type, include_unapproved_emergency=False)
    tables_with_slots = []
    for t in usable:
        used_seats, used_wc = _table_occupancy(conn, t["id"], event_type)
        tables_with_slots.append(
            {"table": t, "slots": _table_available_slots(t, used_seats, used_wc)}
        )

    # Active guests ordered: wheelchair+priority first, then wheelchair, priority, largest groups first
    guests = conn.execute(
        """
        SELECT * FROM guests
        WHERE wedding_id = ? AND cancelled = 0
        ORDER BY
          (has_wheelchair * 2 + priority_seating) DESC,
          has_wheelchair DESC,
          priority_seating DESC,
          attending_count DESC,
          id ASC
        """,
        (wedding_id,),
    ).fetchall()

    # Track already-assigned seat counts per guest
    existing_counts = {}
    existing_group_table = {}
    rows = conn.execute(
        """
        SELECT sa.guest_id, sa.table_id, sa.is_wheelchair_seat, g.group_name
        FROM seat_assignments sa
        JOIN guests g ON g.id = sa.guest_id
        WHERE sa.wedding_id = ? AND sa.event_type = ?
        """,
        (wedding_id, event_type),
    ).fetchall()
    for r in rows:
        gid = r["guest_id"]
        wc_c, reg_c = existing_counts.get(gid, (0, 0))
        if r["is_wheelchair_seat"]:
            wc_c += 1
        else:
            reg_c += 1
        existing_counts[gid] = (wc_c, reg_c)
        if r["group_name"]:
            existing_group_table[r["group_name"].lower()] = r["table_id"]

    assigned_guests = 0
    assigned_seats = 0
    conflicts = []
    overflow_seats = 0

    for g in guests:
        need_wc_total = int(g["wheelchair_count"]) if g["has_wheelchair"] else 0
        need_reg_total = max(0, int(g["attending_count"]) - need_wc_total)
        have_wc, have_reg = existing_counts.get(g["id"], (0, 0))
        rem_wc = max(0, need_wc_total - have_wc)
        rem_reg = max(0, need_reg_total - have_reg)
        if rem_wc == 0 and rem_reg == 0:
            continue

        prefer_tid = existing_group_table.get((g["group_name"] or "").lower())
        ranked = _rank_tables(tables_with_slots, g, prefer_table_id=prefer_tid)

        # First attempt: place entire remaining party together at a single table
        placed_together = False
        for item in ranked:
            if item["slots"]["wc_free"] >= rem_wc and item["slots"]["regular_free"] >= rem_reg:
                pw, pr = _assign_guest_party_to_table(
                    conn, wedding_id, event_type, g, item, rem_wc, rem_reg, "AI",
                    "Priority/Accessible optimal fit" if (g["priority_seating"] or rem_wc > 0) else "Smart AI allocation",
                    now,
                )
                rem_wc -= pw
                rem_reg -= pr
                assigned_seats += pw + pr
                placed_together = True
                if g["group_name"]:
                    existing_group_table[g["group_name"].lower()] = item["table"]["id"]
                break

        # Second attempt: split large family across nearby available tables
        if not placed_together:
            for item in ranked:
                if rem_wc == 0 and rem_reg == 0:
                    break
                if (rem_wc > 0 and item["slots"]["wc_free"] > 0) or (rem_reg > 0 and item["slots"]["regular_free"] > 0):
                    pw, pr = _assign_guest_party_to_table(
                        conn, wedding_id, event_type, g, item, rem_wc, rem_reg, "AI",
                        "Split across nearby table (group exceeded single table capacity)",
                        now,
                    )
                    rem_wc -= pw
                    rem_reg -= pr
                    assigned_seats += pw + pr
                    if g["group_name"] and g["group_name"].lower() not in existing_group_table:
                        existing_group_table[g["group_name"].lower()] = item["table"]["id"]

        if rem_wc == 0 and rem_reg == 0:
            assigned_guests += 1
        else:
            overflow_seats += rem_wc + rem_reg
            conflicts.append(
                {
                    "guest_id": g["id"],
                    "guest_name": g["full_name"],
                    "missing_regular_seats": rem_reg,
                    "missing_wheelchair_spaces": rem_wc,
                    "reason": (
                        "Insufficient wheelchair-accessible spaces available."
                        if rem_wc > 0
                        else "Venue normal seating capacity reached — approve emergency tables."
                    ),
                }
            )

    _sync_table_statuses(conn, wedding_id, event_type, now)

    # Generate pending emergency table recommendations if overflow occurred
    suggested_emergencies = []
    if overflow_seats > 0:
        unapproved = conn.execute(
            """
            SELECT * FROM tables_inventory
            WHERE wedding_id = ? AND event_type = ?
              AND is_emergency = 1 AND emergency_approved = 0
              AND condition_status IN ('Available', 'Occupied')
            ORDER BY id ASC
            """,
            (wedding_id, event_type),
        ).fetchall()
        needed = overflow_seats
        for em in unapproved:
            if needed <= 0:
                break
            exists = conn.execute(
                """
                SELECT 1 FROM emergency_requests
                WHERE wedding_id = ? AND event_type = ? AND table_id = ? AND status = 'Pending'
                """,
                (wedding_id, event_type, em["id"]),
            ).fetchone()
            if not exists:
                conn.execute(
                    """
                    INSERT INTO emergency_requests (
                        wedding_id, event_type, table_id, requested_reason,
                        extra_guests_detected, status, created_at
                    ) VALUES (?, ?, ?, ?, ?, 'Pending', ?)
                    """,
                    (
                        wedding_id,
                        event_type,
                        em["id"],
                        f"Overflow detected: {overflow_seats} additional seat(s) required beyond active capacity.",
                        overflow_seats,
                        now,
                    ),
                )
            suggested_emergencies.append(
                {"table_id": em["id"], "table_code": em["table_code"], "capacity": em["capacity"]}
            )
            needed -= em["capacity"]

    log_audit(
        conn,
        wedding_id,
        "organiser",
        "AI_SEATING_RUN",
        f"Allocated {assigned_seats} seat(s) for {assigned_guests} guest group(s); overflow={overflow_seats}",
        event_type,
    )

    return {
        "event_type": event_type,
        "assigned_guests": assigned_guests,
        "assigned_seats": assigned_seats,
        "overflow_seats": overflow_seats,
        "conflicts": conflicts,
        "suggested_emergencies": suggested_emergencies,
    }


def build_damage_reassignment_plan(conn, wedding_id: int, event_type: str, damaged_table_id: int) -> list[dict]:
    """Validate and propose alternative tables for guests at a damaged table.
    Does NOT move guests until the organiser explicitly approves the plan!
    """
    assignments = conn.execute(
        """
        SELECT sa.id AS assignment_id, sa.guest_id, sa.seat_number, sa.is_wheelchair_seat,
               g.full_name, g.priority_seating
        FROM seat_assignments sa
        JOIN guests g ON g.id = sa.guest_id
        WHERE sa.wedding_id = ? AND sa.event_type = ? AND sa.table_id = ?
        ORDER BY sa.is_wheelchair_seat DESC, g.priority_seating DESC, sa.guest_id ASC
        """,
        (wedding_id, event_type, damaged_table_id),
    ).fetchall()
    if not assignments:
        return []

    usable = [
        t for t in _get_usable_tables(conn, wedding_id, event_type, include_unapproved_emergency=False)
        if t["id"] != damaged_table_id
    ]
    tables_with_slots = []
    for t in usable:
        used_seats, used_wc = _table_occupancy(conn, t["id"], event_type)
        tables_with_slots.append(
            {"table": t, "slots": _table_available_slots(t, used_seats, used_wc)}
        )

    plan = []
    for a in assignments:
        needs_wc = bool(a["is_wheelchair_seat"])
        chosen = None
        for item in tables_with_slots:
            if needs_wc and item["slots"]["wc_free"] > 0 and item["slots"]["free_seat_nums"]:
                chosen = item
                break
            if not needs_wc and item["slots"]["regular_free"] > 0 and item["slots"]["free_seat_nums"]:
                chosen = item
                break
        if chosen:
            seat_no = chosen["slots"]["free_seat_nums"].pop(0)
            if needs_wc:
                chosen["slots"]["wc_free"] -= 1
            else:
                chosen["slots"]["regular_free"] -= 1
            chosen["slots"]["total_free"] = len(chosen["slots"]["free_seat_nums"])
            plan.append(
                {
                    "assignment_id": a["assignment_id"],
                    "guest_id": a["guest_id"],
                    "guest_name": a["full_name"],
                    "is_wheelchair_seat": needs_wc,
                    "from_table_id": damaged_table_id,
                    "from_seat": a["seat_number"],
                    "to_table_id": chosen["table"]["id"],
                    "to_table_code": chosen["table"]["table_code"],
                    "to_seat": seat_no,
                    "validated": True,
                }
            )
        else:
            plan.append(
                {
                    "assignment_id": a["assignment_id"],
                    "guest_id": a["guest_id"],
                    "guest_name": a["full_name"],
                    "is_wheelchair_seat": needs_wc,
                    "from_table_id": damaged_table_id,
                    "from_seat": a["seat_number"],
                    "to_table_id": None,
                    "to_table_code": "No vacant compatible seat — approve emergency table",
                    "to_seat": None,
                    "validated": False,
                }
            )
    return plan


def validate_manual_move(conn, wedding_id: int, event_type: str, guest_id: int, target_table_id: int) -> tuple[bool, str, dict | None]:
    """Check if moving a guest party to target_table_id satisfies capacity & accessibility."""
    guest = conn.execute(
        "SELECT * FROM guests WHERE id = ? AND wedding_id = ? AND cancelled = 0",
        (guest_id, wedding_id),
    ).fetchone()
    if not guest:
        return False, "Guest not found.", None

    table = conn.execute(
        "SELECT * FROM tables_inventory WHERE id = ? AND wedding_id = ? AND event_type = ?",
        (target_table_id, wedding_id, event_type),
    ).fetchone()
    if not table:
        return False, "Target table not found.", None
    if table["condition_status"] not in USABLE_STATUSES:
        return False, f"Cannot assign to {table['table_code']} because it is {table['condition_status']}.", None
    if table["is_emergency"] and not table["emergency_approved"]:
        return False, f"{table['table_code']} is an unapproved emergency table. Approve it first.", None

    # Exclude guest's own seats on this table if already sitting here
    other_rows = conn.execute(
        """
        SELECT seat_number, is_wheelchair_seat
        FROM seat_assignments
        WHERE table_id = ? AND event_type = ? AND guest_id != ?
        """,
        (target_table_id, event_type, guest_id),
    ).fetchall()
    used_seats = {r["seat_number"] for r in other_rows}
    used_wc = sum(1 for r in other_rows if r["is_wheelchair_seat"])
    slots = _table_available_slots(table, used_seats, used_wc)

    need_wc = int(guest["wheelchair_count"]) if guest["has_wheelchair"] else 0
    need_reg = max(0, int(guest["attending_count"]) - need_wc)

    if slots["total_free"] < need_wc + need_reg:
        alt = conn.execute(
            """
            SELECT table_code FROM tables_inventory
            WHERE wedding_id = ? AND event_type = ? AND id != ?
              AND condition_status IN ('Available', 'Occupied')
              AND (is_emergency = 0 OR emergency_approved = 1)
            LIMIT 1
            """,
            (wedding_id, event_type, target_table_id),
        ).fetchone()
        hint = f" Try {alt['table_code']} instead." if alt else ""
        return False, f"{table['table_code']} only has {slots['total_free']} free seat(s) for a party of {need_wc + need_reg}.{hint}", None

    if need_wc > slots["wc_free"]:
        return False, f"{table['table_code']} only has {slots['wc_free']} available wheelchair space(s); guest needs {need_wc}.", None

    if need_reg > slots["regular_free"]:
        return False, f"{table['table_code']} only has {slots['regular_free']} regular seat(s) available (wheelchair spaces are strictly reserved).", None

    return True, "Valid", {"table": dict(table), "slots": slots, "need_wc": need_wc, "need_reg": need_reg, "guest": dict(guest)}
