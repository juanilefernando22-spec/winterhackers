"""Deterministic constraint-solving seating engine backed by SQLAlchemy transactions.

Guarantees (never delegated to an LLM):
  1. Never exceeds physical table capacity.
  2. Never assigns one physical seat to two guests (enforced in code AND DB UNIQUE constraints).
  3. Reserves wheelchair seats strictly for wheelchair-dependent attendees.
  4. Keeps Reception and Marriage inventories completely isolated.
  5. Places priority guests at front-row accessible tables.
  6. Keeps families/groups together whenever a compatible table has space.
  7. Never assigns seats at Damaged, Under Maintenance, or Unavailable tables.
  8. Never auto-uses unapproved emergency tables.
  9. Never auto-moves guests from damaged tables — builds validated plans for organiser approval.
"""
import json
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..models import (
    AccessibilityRequirement,
    AttendanceRecord,
    EmergencyRequest,
    EventTable,
    GuestGroup,
    GuestRegistration,
    Seat,
    SeatingAssignment,
    SeatingChangeHistory,
    TableConditionReport,
)

USABLE_STATUSES = ("Available", "Occupied")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def log_history(db: Session, wedding_id: int, actor_role: str, action: str, details: str = "", event_type: str = "reception") -> None:
    db.add(
        SeatingChangeHistory(
            wedding_id=wedding_id,
            event_type=event_type,
            actor_role=actor_role,
            action=action,
            details=(details or "")[:500],
            created_at=_now(),
        )
    )


def create_seats_for_table(db: Session, table: EventTable) -> None:
    """Create individual Seat rows matching table capacity and wheelchair_capacity."""
    wc_left = int(table.wheelchair_capacity)
    for sn in range(1, int(table.capacity) + 1):
        is_wc = wc_left > 0
        if is_wc:
            wc_left -= 1
        db.add(
            Seat(
                table_id=table.id,
                seat_number=sn,
                is_wheelchair_reserved=is_wc,
                is_priority_seat=bool(table.is_priority_zone),
            )
        )
    db.flush()


def create_tables_for_wedding(
    db: Session,
    wedding_id: int,
    event_type: str,
    normal_count: int,
    seats_per_table: int,
    wheelchair_spaces: int,
    emergency_count: int = 0,
) -> None:
    prefix = "R" if event_type == "reception" else "M"
    cols = 4
    remaining_wc = max(0, int(wheelchair_spaces))
    priority_count = max(2, min(4, normal_count // 2))
    normal_tables: list[EventTable] = []

    for idx in range(normal_count):
        col, row = idx % cols, idx // cols
        is_prio = idx < priority_count
        wc_here = 0
        if remaining_wc > 0 and (is_prio or row == 0 or col in (0, cols - 1)):
            wc_here = min(2, remaining_wc, max(1, seats_per_table // 4))
            remaining_wc -= wc_here
        t = EventTable(
            wedding_id=wedding_id,
            event_type=event_type,
            table_code=f"{prefix}-T{idx + 1}",
            label=f"Table {idx + 1}" + (" · Royal Front" if is_prio else ""),
            row_group="Front Row" if is_prio else ("Middle" if row < 2 else "Garden Wing"),
            pos_x=col,
            pos_y=row,
            capacity=seats_per_table,
            wheelchair_capacity=wc_here,
            is_priority_zone=is_prio,
            is_emergency=False,
            emergency_approved=False,
            condition_status="Available",
            condition_note="",
            updated_at=_now(),
        )
        db.add(t)
        normal_tables.append(t)

    db.flush()
    if remaining_wc > 0:
        for t in normal_tables:
            if remaining_wc <= 0:
                break
            can_add = max(0, (t.capacity - 1) - t.wheelchair_capacity)
            add = min(remaining_wc, can_add)
            if add > 0:
                t.wheelchair_capacity += add
                remaining_wc -= add
    for t in normal_tables:
        create_seats_for_table(db, t)

    base_row = (normal_count + cols - 1) // cols
    for idx in range(emergency_count):
        em = EventTable(
            wedding_id=wedding_id,
            event_type=event_type,
            table_code=f"{prefix}-E{idx + 1}",
            label=f"Emergency Table {idx + 1}",
            row_group="Emergency Reserve",
            pos_x=idx % cols,
            pos_y=base_row + (idx // cols),
            capacity=seats_per_table,
            wheelchair_capacity=0,
            is_priority_zone=False,
            is_emergency=True,
            emergency_approved=False,
            condition_status="Available",
            condition_note="Awaiting organiser approval",
            updated_at=_now(),
        )
        db.add(em)
        db.flush()
        create_seats_for_table(db, em)


def _slots_for_table(db: Session, table: EventTable, exclude_guest_id: int | None = None) -> dict:
    seats = db.scalars(select(Seat).where(Seat.table_id == table.id).order_by(Seat.seat_number)).all()
    stmt = select(SeatingAssignment).where(SeatingAssignment.table_id == table.id)
    if exclude_guest_id is not None:
        stmt = stmt.where(SeatingAssignment.guest_id != exclude_guest_id)
    used_rows = db.scalars(stmt).all()
    used_seat_ids = {r.seat_id for r in used_rows}

    free_wc = [s for s in seats if s.is_wheelchair_reserved and s.id not in used_seat_ids]
    free_reg = [s for s in seats if not s.is_wheelchair_reserved and s.id not in used_seat_ids]
    return {
        "free_wc": free_wc,
        "free_reg": free_reg,
        "wc_free": len(free_wc),
        "reg_free": len(free_reg),
        "total_free": len(free_wc) + len(free_reg),
    }


def _guest_needs(db: Session, guest: GuestRegistration) -> tuple[int, int]:
    acc = db.scalar(select(AccessibilityRequirement).where(AccessibilityRequirement.guest_id == guest.id))
    wc = int(acc.wheelchair_count) if (acc and acc.has_wheelchair) else 0
    wc = min(wc, int(guest.attending_count))
    reg = max(0, int(guest.attending_count) - wc)
    return wc, reg


def _rank_candidates(items: list[dict], guest: GuestRegistration, need_wc: int, need_reg: int, prefer_tid: int | None) -> list[dict]:
    party = need_wc + need_reg
    scored = []
    for it in items:
        t: EventTable = it["table"]
        s = it["slots"]
        score = 0.0
        if s["wc_free"] >= need_wc and s["reg_free"] >= need_reg:
            score += 200.0
        if guest.priority_seating and t.is_priority_zone:
            score += 120.0
        elif not guest.priority_seating and t.is_priority_zone:
            score -= 35.0
        if need_wc > 0 and s["wc_free"] >= need_wc:
            score += 150.0
        elif need_wc > 0 and s["wc_free"] > 0:
            score += 40.0
        if not t.is_emergency:
            score += 60.0
        if prefer_tid and t.id == prefer_tid:
            score += 140.0
        if s["total_free"] >= party:
            score += max(0.0, 20.0 - (s["total_free"] - party) * 1.5)
        score += max(0.0, 10.0 - t.id * 0.05)
        scored.append((score, it))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [x[1] for x in scored]


def sync_table_statuses(db: Session, wedding_id: int, event_type: str) -> None:
    tables = db.scalars(
        select(EventTable).where(
            EventTable.wedding_id == wedding_id,
            EventTable.event_type == event_type,
            EventTable.condition_status.in_(USABLE_STATUSES),
        )
    ).all()
    for t in tables:
        cnt = db.scalar(select(func.count(SeatingAssignment.id)).where(SeatingAssignment.table_id == t.id)) or 0
        new_status = "Occupied" if cnt > 0 else "Available"
        if t.condition_status != new_status:
            t.condition_status = new_status
            t.updated_at = _now()


def run_allocation(db: Session, wedding_id: int, event_type: str = "reception", preserve_existing: bool = True) -> dict:
    """Allocate guests atomically inside the active SQLAlchemy transaction."""
    if not preserve_existing:
        db.execute(
            delete(SeatingAssignment).where(
                SeatingAssignment.wedding_id == wedding_id,
                SeatingAssignment.event_type == event_type,
            )
        )
        db.flush()

    usable_tables = db.scalars(
        select(EventTable)
        .where(
            EventTable.wedding_id == wedding_id,
            EventTable.event_type == event_type,
            EventTable.condition_status.in_(USABLE_STATUSES),
            (EventTable.is_emergency == False) | (EventTable.emergency_approved == True),  # noqa: E712
        )
        .order_by(EventTable.is_emergency, EventTable.is_priority_zone.desc(), EventTable.pos_y, EventTable.pos_x, EventTable.id)
    ).all()

    cache = [{"table": t, "slots": _slots_for_table(db, t)} for t in usable_tables]

    # Map existing assignments
    existing_counts: dict[int, list[int]] = {}
    group_table: dict[int, int] = {}
    all_existing = db.scalars(
        select(SeatingAssignment).where(
            SeatingAssignment.wedding_id == wedding_id,
            SeatingAssignment.event_type == event_type,
        )
    ).all()
    guest_map = {
        g.id: g
        for g in db.scalars(
            select(GuestRegistration).where(
                GuestRegistration.wedding_id == wedding_id,
                GuestRegistration.cancelled == False,  # noqa: E712
            )
        ).all()
    }
    for a in all_existing:
        counts = existing_counts.setdefault(a.guest_id, [0, 0])
        if a.is_wheelchair_seat:
            counts[0] += 1
        else:
            counts[1] += 1
        g = guest_map.get(a.guest_id)
        if g and g.group_id:
            group_table[g.group_id] = a.table_id

    # Sort guests: wheelchair + priority first, then priority, then largest party
    ordered_guests = []
    for g in guest_map.values():
        need_wc, need_reg = _guest_needs(db, g)
        ordered_guests.append((g, need_wc, need_reg))
    ordered_guests.sort(
        key=lambda x: (
            -(int(x[1] > 0) * 2 + int(x[0].priority_seating)),
            -int(x[1] > 0),
            -int(x[0].priority_seating),
            -(x[1] + x[2]),
            x[0].id,
        )
    )

    assigned_guests = 0
    assigned_seats = 0
    overflow_seats = 0
    conflicts = []

    def _place(guest: GuestRegistration, item: dict, max_wc: int, max_reg: int, note: str) -> tuple[int, int]:
        s = item["slots"]
        t: EventTable = item["table"]
        take_wc = s["free_wc"][:max_wc]
        take_reg = s["free_reg"][:max_reg]
        s["free_wc"] = s["free_wc"][len(take_wc):]
        s["free_reg"] = s["free_reg"][len(take_reg):]
        s["wc_free"] = len(s["free_wc"])
        s["reg_free"] = len(s["free_reg"])
        s["total_free"] = s["wc_free"] + s["reg_free"]

        now = _now()
        for seat in take_wc:
            db.add(
                SeatingAssignment(
                    wedding_id=wedding_id,
                    event_type=event_type,
                    table_id=t.id,
                    seat_id=seat.id,
                    guest_id=guest.id,
                    seat_number=seat.seat_number,
                    is_wheelchair_seat=True,
                    is_priority_seat=bool(guest.priority_seating),
                    assigned_by="OR-Deterministic",
                    note=note,
                    created_at=now,
                )
            )
        for seat in take_reg:
            db.add(
                SeatingAssignment(
                    wedding_id=wedding_id,
                    event_type=event_type,
                    table_id=t.id,
                    seat_id=seat.id,
                    guest_id=guest.id,
                    seat_number=seat.seat_number,
                    is_wheelchair_seat=False,
                    is_priority_seat=bool(guest.priority_seating),
                    assigned_by="OR-Deterministic",
                    note=note,
                    created_at=now,
                )
            )
        return len(take_wc), len(take_reg)

    for g, need_wc_total, need_reg_total in ordered_guests:
        have_wc, have_reg = existing_counts.get(g.id, [0, 0])
        rem_wc = max(0, need_wc_total - have_wc)
        rem_reg = max(0, need_reg_total - have_reg)
        if rem_wc == 0 and rem_reg == 0:
            continue
        prefer_tid = group_table.get(g.group_id) if g.group_id else None
        ranked = _rank_candidates(cache, g, rem_wc, rem_reg, prefer_tid)

        placed_together = False
        for it in ranked:
            if it["slots"]["wc_free"] >= rem_wc and it["slots"]["reg_free"] >= rem_reg:
                pw, pr = _place(g, it, rem_wc, rem_reg, "Priority/Accessible optimal fit" if (g.priority_seating or rem_wc > 0) else "Smart deterministic allocation")
                rem_wc -= pw
                rem_reg -= pr
                assigned_seats += pw + pr
                placed_together = True
                if g.group_id:
                    group_table[g.group_id] = it["table"].id
                break

        if not placed_together:
            for it in ranked:
                if rem_wc == 0 and rem_reg == 0:
                    break
                if (rem_wc > 0 and it["slots"]["wc_free"] > 0) or (rem_reg > 0 and it["slots"]["reg_free"] > 0):
                    pw, pr = _place(g, it, rem_wc, rem_reg, "Split across nearby table")
                    rem_wc -= pw
                    rem_reg -= pr
                    assigned_seats += pw + pr
                    if g.group_id and g.group_id not in group_table:
                        group_table[g.group_id] = it["table"].id

        if rem_wc == 0 and rem_reg == 0:
            assigned_guests += 1
        else:
            overflow_seats += rem_wc + rem_reg
            conflicts.append(
                {
                    "guest_id": g.id,
                    "guest_name": g.full_name,
                    "missing_regular_seats": rem_reg,
                    "missing_wheelchair_spaces": rem_wc,
                    "reason": "Insufficient wheelchair-accessible spaces." if rem_wc > 0 else "Venue normal seating capacity reached — approve emergency tables.",
                }
            )

    db.flush()
    sync_table_statuses(db, wedding_id, event_type)

    suggested = []
    if overflow_seats > 0:
        unapproved = db.scalars(
            select(EventTable)
            .where(
                EventTable.wedding_id == wedding_id,
                EventTable.event_type == event_type,
                EventTable.is_emergency == True,  # noqa: E712
                EventTable.emergency_approved == False,  # noqa: E712
                EventTable.condition_status.in_(USABLE_STATUSES),
            )
            .order_by(EventTable.id)
        ).all()
        needed = overflow_seats
        for em in unapproved:
            if needed <= 0:
                break
            exists = db.scalar(
                select(EmergencyRequest).where(
                    EmergencyRequest.wedding_id == wedding_id,
                    EmergencyRequest.event_type == event_type,
                    EmergencyRequest.table_id == em.id,
                    EmergencyRequest.status == "Pending",
                )
            )
            if not exists:
                db.add(
                    EmergencyRequest(
                        wedding_id=wedding_id,
                        event_type=event_type,
                        table_id=em.id,
                        requested_reason=f"Overflow detected: {overflow_seats} additional seat(s) needed beyond active capacity.",
                        extra_guests_detected=overflow_seats,
                        status="Pending",
                        created_at=_now(),
                    )
                )
            suggested.append({"table_id": em.id, "table_code": em.table_code, "capacity": em.capacity})
            needed -= em.capacity

    log_history(db, wedding_id, "organiser", "AI_SEATING_RUN", f"Allocated {assigned_seats} seat(s) for {assigned_guests} guest group(s); overflow={overflow_seats}", event_type)
    db.commit()
    return {
        "event_type": event_type,
        "assigned_guests": assigned_guests,
        "assigned_seats": assigned_seats,
        "overflow_seats": overflow_seats,
        "conflicts": conflicts,
        "suggested_emergencies": suggested,
        "stats": compute_stats(db, wedding_id, event_type),
    }


def validate_and_move_guest(db: Session, wedding_id: int, event_type: str, guest_id: int, target_table_id: int) -> tuple[bool, str, dict]:
    guest = db.scalar(
        select(GuestRegistration).where(
            GuestRegistration.id == guest_id,
            GuestRegistration.wedding_id == wedding_id,
            GuestRegistration.cancelled == False,  # noqa: E712
        )
    )
    if not guest:
        return False, "Guest not found or cancelled.", {}
    table = db.scalar(
        select(EventTable).where(
            EventTable.id == target_table_id,
            EventTable.wedding_id == wedding_id,
            EventTable.event_type == event_type,
        )
    )
    if not table:
        return False, "Target table not found for this wedding/event.", {}
    if table.condition_status not in USABLE_STATUSES:
        return False, f"Cannot assign to {table.table_code}: table is {table.condition_status}.", {}
    if table.is_emergency and not table.emergency_approved:
        return False, f"{table.table_code} is an unapproved emergency table. Approve it first.", {}

    need_wc, need_reg = _guest_needs(db, guest)
    slots = _slots_for_table(db, table, exclude_guest_id=guest.id)
    if slots["total_free"] < need_wc + need_reg:
        return False, f"{table.table_code} only has {slots['total_free']} free seat(s) for a party of {need_wc + need_reg}.", {}
    if need_wc > slots["wc_free"]:
        return False, f"{table.table_code} only has {slots['wc_free']} wheelchair space(s); guest needs {need_wc}.", {}
    if need_reg > slots["reg_free"]:
        return False, f"{table.table_code} only has {slots['reg_free']} regular seat(s) (wheelchair spaces are reserved).", {}

    db.execute(
        delete(SeatingAssignment).where(
            SeatingAssignment.wedding_id == wedding_id,
            SeatingAssignment.event_type == event_type,
            SeatingAssignment.guest_id == guest.id,
        )
    )
    db.flush()
    now = _now()
    seats_used = []
    for seat in slots["free_wc"][:need_wc]:
        db.add(
            SeatingAssignment(
                wedding_id=wedding_id,
                event_type=event_type,
                table_id=table.id,
                seat_id=seat.id,
                guest_id=guest.id,
                seat_number=seat.seat_number,
                is_wheelchair_seat=True,
                is_priority_seat=bool(guest.priority_seating),
                assigned_by="Manual",
                note="Organiser validated move",
                created_at=now,
            )
        )
        seats_used.append(seat.seat_number)
    for seat in slots["free_reg"][:need_reg]:
        db.add(
            SeatingAssignment(
                wedding_id=wedding_id,
                event_type=event_type,
                table_id=table.id,
                seat_id=seat.id,
                guest_id=guest.id,
                seat_number=seat.seat_number,
                is_wheelchair_seat=False,
                is_priority_seat=bool(guest.priority_seating),
                assigned_by="Manual",
                note="Organiser validated move",
                created_at=now,
            )
        )
        seats_used.append(seat.seat_number)
    db.flush()
    sync_table_statuses(db, wedding_id, event_type)
    log_history(db, wedding_id, "organiser", "MANUAL_MOVE", f"Moved {guest.full_name} to {table.table_code} (Seats {seats_used})", event_type)
    db.commit()
    return True, "Moved", {"table_code": table.table_code, "seats": sorted(seats_used)}


def build_damage_plan(db: Session, wedding_id: int, event_type: str, damaged_table_id: int) -> list[dict]:
    affected = db.scalars(
        select(SeatingAssignment)
        .where(
            SeatingAssignment.wedding_id == wedding_id,
            SeatingAssignment.event_type == event_type,
            SeatingAssignment.table_id == damaged_table_id,
        )
        .order_by(SeatingAssignment.is_wheelchair_seat.desc(), SeatingAssignment.is_priority_seat.desc(), SeatingAssignment.id)
    ).all()
    if not affected:
        return []

    others = db.scalars(
        select(EventTable)
        .where(
            EventTable.wedding_id == wedding_id,
            EventTable.event_type == event_type,
            EventTable.id != damaged_table_id,
            EventTable.condition_status.in_(USABLE_STATUSES),
            (EventTable.is_emergency == False) | (EventTable.emergency_approved == True),  # noqa: E712
        )
        .order_by(EventTable.is_emergency, EventTable.is_priority_zone.desc(), EventTable.id)
    ).all()
    cache = [{"table": t, "slots": _slots_for_table(db, t)} for t in others]
    guest_names = {
        g.id: g.full_name
        for g in db.scalars(select(GuestRegistration).where(GuestRegistration.wedding_id == wedding_id)).all()
    }
    plan = []
    for a in affected:
        chosen = None
        for it in cache:
            if a.is_wheelchair_seat and it["slots"]["free_wc"]:
                chosen = (it, it["slots"]["free_wc"].pop(0))
                break
            if not a.is_wheelchair_seat and it["slots"]["free_reg"]:
                chosen = (it, it["slots"]["free_reg"].pop(0))
                break
        if chosen:
            it, seat = chosen
            plan.append(
                {
                    "assignment_id": a.id,
                    "guest_id": a.guest_id,
                    "guest_name": guest_names.get(a.guest_id, ""),
                    "is_wheelchair_seat": bool(a.is_wheelchair_seat),
                    "from_table_id": damaged_table_id,
                    "from_seat": a.seat_number,
                    "to_table_id": it["table"].id,
                    "to_table_code": it["table"].table_code,
                    "to_seat_id": seat.id,
                    "to_seat": seat.seat_number,
                    "validated": True,
                }
            )
        else:
            plan.append(
                {
                    "assignment_id": a.id,
                    "guest_id": a.guest_id,
                    "guest_name": guest_names.get(a.guest_id, ""),
                    "is_wheelchair_seat": bool(a.is_wheelchair_seat),
                    "from_table_id": damaged_table_id,
                    "from_seat": a.seat_number,
                    "to_table_id": None,
                    "to_table_code": "No compatible vacant seat — approve emergency table",
                    "to_seat_id": None,
                    "to_seat": None,
                    "validated": False,
                }
            )
    return plan


def guest_assignment_summary(db: Session, guest_id: int, event_type: str) -> dict:
    rows = db.execute(
        select(SeatingAssignment, EventTable)
        .join(EventTable, EventTable.id == SeatingAssignment.table_id)
        .where(SeatingAssignment.guest_id == guest_id, SeatingAssignment.event_type == event_type)
        .order_by(EventTable.table_code, SeatingAssignment.seat_number)
    ).all()
    if not rows:
        return {"assigned": False, "tables": [], "summary": "Unassigned"}
    grouped: dict[int, dict] = {}
    for asg, tbl in rows:
        entry = grouped.setdefault(
            tbl.id,
            {
                "table_id": tbl.id,
                "table_code": tbl.table_code,
                "label": tbl.label,
                "row_group": tbl.row_group,
                "condition_status": tbl.condition_status,
                "is_emergency": bool(tbl.is_emergency),
                "seat_numbers": [],
                "wheelchair_seats": [],
            },
        )
        entry["seat_numbers"].append(asg.seat_number)
        if asg.is_wheelchair_seat:
            entry["wheelchair_seats"].append(asg.seat_number)
    tables = list(grouped.values())
    summary = "; ".join(f"{t['table_code']} (Seats {', '.join(str(x) for x in t['seat_numbers'])})" for t in tables)
    return {"assigned": True, "tables": tables, "summary": summary}


def compute_stats(db: Session, wedding_id: int, event_type: str = "reception") -> dict:
    guests = db.scalars(
        select(GuestRegistration).where(
            GuestRegistration.wedding_id == wedding_id,
            GuestRegistration.cancelled == False,  # noqa: E712
        )
    ).all()
    att_map = {
        a.guest_id: a.status
        for a in db.scalars(
            select(AttendanceRecord).where(
                AttendanceRecord.wedding_id == wedding_id,
                AttendanceRecord.event_type == event_type,
            )
        ).all()
    }
    total_reg = len(guests)
    total_expected = sum(int(g.attending_count) for g in guests)
    arrived_guests = sum(1 for g in guests if att_map.get(g.id) == "Arrived")
    arrived_heads = sum(int(g.attending_count) for g in guests if att_map.get(g.id) == "Arrived")
    wc_needed = 0
    for g in guests:
        wc, _ = _guest_needs(db, g)
        wc_needed += wc
    additional_guests = sum(int(g.attending_count) for g in guests if g.is_walk_in)
    priority_guests = sum(1 for g in guests if g.priority_seating)

    tables = db.scalars(
        select(EventTable).where(EventTable.wedding_id == wedding_id, EventTable.event_type == event_type)
    ).all()
    usable_normal = [t for t in tables if not t.is_emergency and t.condition_status in USABLE_STATUSES]
    usable_em = [t for t in tables if t.is_emergency and t.emergency_approved and t.condition_status in USABLE_STATUSES]
    reserve_em = [t for t in tables if t.is_emergency and not t.emergency_approved and t.condition_status in USABLE_STATUSES]
    damaged = [t for t in tables if t.condition_status not in USABLE_STATUSES]

    active_cap = sum(int(t.capacity) for t in usable_normal + usable_em)
    wc_cap = sum(int(t.wheelchair_capacity) for t in usable_normal + usable_em)
    em_avail = sum(int(t.capacity) for t in reserve_em)
    usable_ids = {t.id for t in usable_normal + usable_em}
    occupied = (
        db.scalar(
            select(func.count(SeatingAssignment.id)).where(
                SeatingAssignment.wedding_id == wedding_id,
                SeatingAssignment.event_type == event_type,
                SeatingAssignment.table_id.in_(usable_ids) if usable_ids else False,
            )
        )
        or 0
    )
    open_dmg = (
        db.scalar(
            select(func.count(TableConditionReport.id)).where(
                TableConditionReport.wedding_id == wedding_id,
                TableConditionReport.event_type == event_type,
                TableConditionReport.status == "Open",
            )
        )
        or 0
    )
    pending_em = (
        db.scalar(
            select(func.count(EmergencyRequest.id)).where(
                EmergencyRequest.wedding_id == wedding_id,
                EmergencyRequest.event_type == event_type,
                EmergencyRequest.status == "Pending",
            )
        )
        or 0
    )
    return {
        "event_type": event_type,
        "total_registered_guests": total_reg,
        "total_expected_attendees": total_expected,
        "arrived_guests": arrived_guests,
        "arrived_heads": arrived_heads,
        "not_arrived_guests": max(0, total_reg - arrived_guests),
        "occupied_seats": occupied,
        "available_seats": max(0, active_cap - occupied),
        "active_capacity": active_cap,
        "wheelchair_required": wc_needed,
        "wheelchair_capacity": wc_cap,
        "emergency_seats_available": em_avail,
        "additional_guests": additional_guests,
        "priority_guests": priority_guests,
        "overflow_seats": max(0, total_expected - active_cap),
        "damaged_tables_count": len(damaged),
        "open_damage_alerts": open_dmg,
        "pending_emergencies": pending_em,
    }


def serialize_seating_map(db: Session, wedding_id: int, event_type: str = "reception") -> dict:
    tables = db.scalars(
        select(EventTable)
        .where(EventTable.wedding_id == wedding_id, EventTable.event_type == event_type)
        .order_by(EventTable.is_emergency, EventTable.pos_y, EventTable.pos_x, EventTable.id)
    ).all()
    guests = {
        g.id: g
        for g in db.scalars(select(GuestRegistration).where(GuestRegistration.wedding_id == wedding_id)).all()
    }
    groups = {
        gr.id: gr.name
        for gr in db.scalars(select(GuestGroup).where(GuestGroup.wedding_id == wedding_id)).all()
    }
    att_map = {
        a.guest_id: a.status
        for a in db.scalars(
            select(AttendanceRecord).where(AttendanceRecord.wedding_id == wedding_id, AttendanceRecord.event_type == event_type)
        ).all()
    }
    asg_all = db.scalars(
        select(SeatingAssignment).where(
            SeatingAssignment.wedding_id == wedding_id,
            SeatingAssignment.event_type == event_type,
        )
    ).all()
    assigned_guest_ids = {a.guest_id for a in asg_all}
    asg_by_table: dict[int, list[SeatingAssignment]] = {}
    for a in asg_all:
        asg_by_table.setdefault(a.table_id, []).append(a)

    out_tables = []
    for t in tables:
        seats = db.scalars(select(Seat).where(Seat.table_id == t.id).order_by(Seat.seat_number)).all()
        by_num = {a.seat_number: a for a in asg_by_table.get(t.id, [])}
        seat_list = []
        for s in seats:
            a = by_num.get(s.seat_number)
            if a:
                g = guests.get(a.guest_id)
                seat_list.append(
                    {
                        "assignment_id": a.id,
                        "seat_id": s.id,
                        "seat_number": s.seat_number,
                        "status": "Wheelchair" if a.is_wheelchair_seat else ("Priority" if a.is_priority_seat else "Occupied"),
                        "is_wheelchair_seat": bool(a.is_wheelchair_seat),
                        "is_priority_seat": bool(a.is_priority_seat),
                        "guest_id": a.guest_id,
                        "guest_name": g.full_name if g else "",
                        "registration_id": g.registration_id if g else "",
                        "group_name": groups.get(g.group_id, "") if g else "",
                        "arrived": att_map.get(a.guest_id) == "Arrived",
                    }
                )
            elif t.condition_status not in USABLE_STATUSES:
                seat_list.append({"seat_id": s.id, "seat_number": s.seat_number, "status": "Unavailable", "guest_id": None})
            elif s.is_wheelchair_reserved:
                seat_list.append({"seat_id": s.id, "seat_number": s.seat_number, "status": "WheelchairReserved", "guest_id": None})
            elif t.is_priority_zone:
                seat_list.append({"seat_id": s.id, "seat_number": s.seat_number, "status": "PriorityAvailable", "guest_id": None})
            else:
                seat_list.append({"seat_id": s.id, "seat_number": s.seat_number, "status": "Available", "guest_id": None})
        occ = len(by_num)
        out_tables.append(
            {
                "id": t.id,
                "event_type": t.event_type,
                "table_code": t.table_code,
                "label": t.label,
                "row_group": t.row_group,
                "capacity": t.capacity,
                "wheelchair_capacity": t.wheelchair_capacity,
                "occupied_count": occ,
                "free_count": max(0, t.capacity - occ),
                "is_priority_zone": t.is_priority_zone,
                "is_emergency": t.is_emergency,
                "emergency_approved": t.emergency_approved,
                "condition_status": t.condition_status,
                "condition_note": t.condition_note,
                "seats": seat_list,
            }
        )

    unassigned = []
    for g in guests.values():
        if not g.cancelled and g.id not in assigned_guest_ids:
            wc, _ = _guest_needs(db, g)
            unassigned.append(
                {
                    "id": g.id,
                    "full_name": g.full_name,
                    "registration_id": g.registration_id,
                    "attending_count": g.attending_count,
                    "has_wheelchair": wc > 0,
                    "wheelchair_count": wc,
                    "priority_seating": g.priority_seating,
                    "group_name": groups.get(g.group_id, ""),
                }
            )
    return {
        "event_type": event_type,
        "tables": out_tables,
        "unassigned_guests": unassigned,
        "stats": compute_stats(db, wedding_id, event_type),
    }


def anonymized_bedrock_context(db: Session, wedding_id: int, event_type: str) -> dict:
    """Strictly anonymized summary (NO names, phone numbers, emails, or tokens) for Amazon Bedrock."""
    stats = compute_stats(db, wedding_id, event_type)
    tables = db.scalars(
        select(EventTable).where(EventTable.wedding_id == wedding_id, EventTable.event_type == event_type)
    ).all()
    guests = db.scalars(
        select(GuestRegistration).where(
            GuestRegistration.wedding_id == wedding_id,
            GuestRegistration.cancelled == False,  # noqa: E712
        )
    ).all()
    party_sizes = [g.attending_count for g in guests]
    return {
        "event_type": event_type,
        "stats": stats,
        "party_count": len(guests),
        "party_size_distribution": {
            "solo_or_pair": sum(1 for n in party_sizes if n <= 2),
            "medium_3_to_5": sum(1 for n in party_sizes if 3 <= n <= 5),
            "large_6_plus": sum(1 for n in party_sizes if n >= 6),
        },
        "tables_summary": [
            {
                "table_code": t.table_code,
                "row_group": t.row_group,
                "capacity": t.capacity,
                "wheelchair_capacity": t.wheelchair_capacity,
                "is_priority_zone": t.is_priority_zone,
                "is_emergency": t.is_emergency,
                "emergency_approved": t.emergency_approved,
                "condition_status": t.condition_status,
            }
            for t in tables
        ],
    }


def serialize_damage_report(r: TableConditionReport, table: EventTable) -> dict:
    try:
        plan = json.loads(r.proposed_plan_json or "[]")
    except Exception:
        plan = []
    return {
        "id": r.id,
        "event_type": r.event_type,
        "table_id": r.table_id,
        "table_code": table.table_code,
        "label": table.label,
        "condition_status": r.reported_condition,
        "capacity": table.capacity,
        "severity": r.severity,
        "affected_guests_count": r.affected_guests_count,
        "issue_note": r.issue_note,
        "proposed_plan": plan,
        "status": r.status,
        "created_at": r.created_at.isoformat(),
        "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
    }
