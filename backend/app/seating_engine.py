from __future__ import annotations

import json
import math
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from .models import (
    AttendanceStatus,
    EmergencySuggestion,
    EventSection,
    Guest,
    Seat,
    SeatReservation,
    SeatType,
    SeatingAuditLog,
    TableCondition,
    VenueTable,
)

try:
    from ortools.sat.python import cp_model
    HAS_ORTOOLS = True
except ImportError:
    HAS_ORTOOLS = False


UNAVAILABLE_CONDITIONS = {
    TableCondition.DAMAGED.value,
    TableCondition.UNDER_MAINTENANCE.value,
    TableCondition.UNAVAILABLE.value,
}


def sync_table_seats(db: Session, table: VenueTable) -> None:
    """Ensure Seat rows match table.capacity and table.wheelchair_slots cleanly."""
    existing = db.query(Seat).filter(Seat.table_id == table.id).order_by(Seat.seat_number.asc()).all()
    existing_by_num = {s.seat_number: s for s in existing}

    # Add missing seats
    for num in range(1, table.capacity + 1):
        should_wc = num <= min(table.wheelchair_slots, table.capacity)
        seat_type = (
            SeatType.WHEELCHAIR.value
            if should_wc
            else (
                SeatType.EMERGENCY.value
                if table.is_emergency
                else (SeatType.PRIORITY.value if table.is_priority_zone or table.is_front_row else SeatType.STANDARD.value)
            )
        )
        if num in existing_by_num:
            seat = existing_by_num[num]
            seat.is_reserved_wheelchair = should_wc
            seat.seat_type = seat_type
            seat.is_available = table.condition not in UNAVAILABLE_CONDITIONS and table.is_active
        else:
            db.add(
                Seat(
                    table_id=table.id,
                    seat_number=num,
                    seat_label=f"{table.table_code}-S{num}",
                    seat_type=seat_type,
                    is_reserved_wheelchair=should_wc,
                    is_available=table.condition not in UNAVAILABLE_CONDITIONS and table.is_active,
                )
            )

    # Remove excess unreserved seats if capacity reduced
    for num, seat in existing_by_num.items():
        if num > table.capacity:
            res = db.query(SeatReservation).filter(SeatReservation.seat_id == seat.id).first()
            if not res:
                db.delete(seat)

    db.flush()


def update_table_condition_occupancy(db: Session, table: VenueTable) -> None:
    """Keep table condition synced between AVAILABLE and OCCUPIED unless damaged/maintenance/unavailable."""
    if table.condition in UNAVAILABLE_CONDITIONS:
        for seat in table.seats:
            seat.is_available = False
        return
    res_count = db.query(SeatReservation).filter(SeatReservation.table_id == table.id).count()
    table.condition = TableCondition.OCCUPIED.value if res_count > 0 else TableCondition.AVAILABLE.value
    for seat in table.seats:
        seat.is_available = table.is_active


def _distance(t1: VenueTable, t2: VenueTable) -> float:
    return math.hypot(t1.pos_x - t2.pos_x, t1.pos_y - t2.pos_y)


def _active_guests_for_section(db: Session, wedding_id: int, section: str) -> List[Guest]:
    q = db.query(Guest).filter(Guest.wedding_id == wedding_id)
    if section == EventSection.RECEPTION.value:
        q = q.filter(
            Guest.attending_reception.is_(True),
            Guest.attendance_status != AttendanceStatus.CANCELLED.value,
        )
    else:
        q = q.filter(
            Guest.attending_marriage.is_(True),
            Guest.marriage_attendance_status != AttendanceStatus.CANCELLED.value,
        )
    return q.order_by(Guest.is_priority.desc(), Guest.attendees_count.desc(), Guest.id.asc()).all()


def _guest_wc_count(guest: Guest) -> int:
    if guest.accessibility and guest.accessibility.requires_accessibility:
        return min(guest.accessibility.wheelchair_users_count, guest.attendees_count)
    return 0


def _table_free_seats(db: Session, table: VenueTable) -> Tuple[List[Seat], List[Seat]]:
    """Returns (free_wheelchair_seats, free_regular_seats) preserving reserved wheelchair spaces."""
    occupied_ids = {
        r.seat_id
        for r in db.query(SeatReservation.seat_id).filter(SeatReservation.table_id == table.id).all()
    }
    seats = db.query(Seat).filter(Seat.table_id == table.id).order_by(Seat.seat_number.asc()).all()
    free_wc = [s for s in seats if s.id not in occupied_ids and s.is_reserved_wheelchair]
    free_reg = [s for s in seats if s.id not in occupied_ids and not s.is_reserved_wheelchair]
    return free_wc, free_reg


def _assign_guest_to_table(
    db: Session,
    wedding_id: int,
    section: str,
    guest: Guest,
    table: VenueTable,
    count_to_seat: int,
    wc_to_seat: int,
    assigned_by: str = "AI_OR_TOOLS",
    locked: bool = False,
    start_member_idx: int = 0,
) -> List[SeatReservation]:
    free_wc, free_reg = _table_free_seats(db, table)
    reg_needed = max(0, count_to_seat - wc_to_seat)

    if len(free_wc) < wc_to_seat or len(free_reg) < reg_needed:
        raise ValueError(
            f"Table {table.table_code} lacks enough matching seats (needs {wc_to_seat} WC & {reg_needed} standard)."
        )

    created: List[SeatReservation] = []
    wc_names = []
    if guest.accessibility and guest.accessibility.affected_guest_names:
        wc_names = [n.strip() for n in guest.accessibility.affected_guest_names.split(",") if n.strip()]

    for i in range(wc_to_seat):
        seat = free_wc[i]
        occ_name = wc_names[i] if i < len(wc_names) else f"{guest.full_name} (WC {i + 1})"
        res = SeatReservation(
            wedding_id=wedding_id,
            event_section=section,
            guest_id=guest.id,
            table_id=table.id,
            seat_id=seat.id,
            occupant_name=occ_name,
            is_wheelchair_seat=True,
            assigned_by=assigned_by,
            is_locked=locked,
        )
        db.add(res)
        created.append(res)

    for j in range(reg_needed):
        seat = free_reg[j]
        member_num = start_member_idx + j + 1
        occ_name = (
            guest.full_name
            if member_num == 1 and start_member_idx == 0 and wc_to_seat == 0
            else f"{guest.full_name} (Guest {member_num})"
        )
        res = SeatReservation(
            wedding_id=wedding_id,
            event_section=section,
            guest_id=guest.id,
            table_id=table.id,
            seat_id=seat.id,
            occupant_name=occ_name,
            is_wheelchair_seat=False,
            assigned_by=assigned_by,
            is_locked=locked,
        )
        db.add(res)
        created.append(res)

    db.flush()
    update_table_condition_occupancy(db, table)
    return created


def run_ai_seating_allocation(
    db: Session,
    wedding_id: int,
    section: str = EventSection.RECEPTION.value,
    preserve_locked: bool = True,
    include_active_emergency: bool = True,
    actor: str = "AI Seating Engine",
) -> dict:
    """
    Runs Google OR-Tools CP-SAT constraint optimization to assign guests to healthy active tables.
    Strictly preserves:
      - Physical table capacity
      - One physical seat per person (no double booking)
      - Reserved wheelchair seats are NEVER used by non-wheelchair attendees
      - Priority guests -> Front row / Priority / Accessible tables
      - Family grouping -> Same table (or nearest adjacent tables when split)
      - Emergency tables are ONLY used when already approved/active
    """
    guests = _active_guests_for_section(db, wedding_id, section)
    tables_q = db.query(VenueTable).filter(
        VenueTable.wedding_id == wedding_id,
        VenueTable.event_section == section,
        VenueTable.is_active.is_(True),
        VenueTable.condition.notin_(UNAVAILABLE_CONDITIONS),
    )
    if not include_active_emergency:
        tables_q = tables_q.filter(VenueTable.is_emergency.is_(False))
    tables = tables_q.order_by(VenueTable.is_emergency.asc(), VenueTable.is_front_row.desc(), VenueTable.table_number.asc()).all()

    for t in tables:
        sync_table_seats(db, t)

    # Clear unlocked reservations (or all if preserve_locked=False) for this section
    existing_res = db.query(SeatReservation).filter(
        SeatReservation.wedding_id == wedding_id,
        SeatReservation.event_section == section,
    ).all()
    locked_guest_ids = set()
    for r in existing_res:
        if preserve_locked and r.is_locked:
            locked_guest_ids.add(r.guest_id)
        else:
            db.delete(r)
    db.flush()

    # Refresh occupancy status for tables
    for t in tables:
        update_table_condition_occupancy(db, t)

    # Build remaining capacities after locked reservations
    remaining_wc: Dict[int, int] = {}
    remaining_reg: Dict[int, int] = {}
    for t in tables:
        free_wc, free_reg = _table_free_seats(db, t)
        remaining_wc[t.id] = len(free_wc)
        remaining_reg[t.id] = len(free_reg)

    # Determine which guests still need seating
    guests_to_seat: List[Guest] = []
    already_locked_count = 0
    for g in guests:
        if g.id in locked_guest_ids:
            already_locked_count += db.query(SeatReservation).filter(
                SeatReservation.guest_id == g.id,
                SeatReservation.event_section == section,
            ).count()
        else:
            guests_to_seat.append(g)

    assignments: List[Tuple[int, int, int, int]] = []  # (guest_id, table_id, total, wc)
    unassigned_guests: List[Guest] = []
    conflicts: List[str] = []

    solver_name = "Google OR-Tools CP-SAT" if HAS_ORTOOLS else "Constraint Greedy Fallback"

    if HAS_ORTOOLS and guests_to_seat and tables:
        model = cp_model.CpModel()
        x: Dict[Tuple[int, int], cp_model.IntVar] = {}  # regular seats assigned from guest i to table j
        w: Dict[Tuple[int, int], cp_model.IntVar] = {}  # wheelchair seats assigned from guest i to table j
        y: Dict[Tuple[int, int], cp_model.IntVar] = {}  # 1 if guest i uses table j
        unseated_reg: Dict[int, cp_model.IntVar] = {}
        unseated_wc: Dict[int, cp_model.IntVar] = {}

        g_wc = {g.id: _guest_wc_count(g) for g in guests_to_seat}
        g_reg = {g.id: g.attendees_count - g_wc[g.id] for g in guests_to_seat}

        for g in guests_to_seat:
            unseated_reg[g.id] = model.NewIntVar(0, g_reg[g.id], f"ureg_{g.id}")
            unseated_wc[g.id] = model.NewIntVar(0, g_wc[g.id], f"uwc_{g.id}")
            for t in tables:
                max_r = min(g_reg[g.id], remaining_reg[t.id])
                max_w = min(g_wc[g.id], remaining_wc[t.id])
                x[(g.id, t.id)] = model.NewIntVar(0, max_r, f"x_{g.id}_{t.id}")
                w[(g.id, t.id)] = model.NewIntVar(0, max_w, f"w_{g.id}_{t.id}")
                y[(g.id, t.id)] = model.NewBoolVar(f"y_{g.id}_{t.id}")
                # Link y with x + w
                model.Add(x[(g.id, t.id)] + w[(g.id, t.id)] <= g.attendees_count * y[(g.id, t.id)])
                model.Add(x[(g.id, t.id)] + w[(g.id, t.id)] >= y[(g.id, t.id)])

            # Every attendee either gets a matching seat or is counted as unseated overflow
            model.Add(sum(x[(g.id, t.id)] for t in tables) + unseated_reg[g.id] == g_reg[g.id])
            model.Add(sum(w[(g.id, t.id)] for t in tables) + unseated_wc[g.id] == g_wc[g.id])

        # Hard physical capacity constraints: NEVER exceed table capacity or consume reserved wheelchair spaces
        for t in tables:
            model.Add(sum(x[(g.id, t.id)] for g in guests_to_seat) <= remaining_reg[t.id])
            model.Add(sum(w[(g.id, t.id)] for g in guests_to_seat) <= remaining_wc[t.id])

        # Objective function (maximize seating satisfaction & rule adherence)
        obj_terms = []
        for g in guests_to_seat:
            # Strongly penalize leaving anyone unseated (especially priority & wheelchair guests)
            miss_penalty = 50000 if g.is_priority else (60000 if g_wc[g.id] > 0 else 25000)
            obj_terms.append(-miss_penalty * (unseated_reg[g.id] + unseated_wc[g.id]))

            # Keep a single party together on as few tables as possible
            for t in tables:
                obj_terms.append(-1200 * y[(g.id, t.id)])

                # Prefer normal tables over emergency tables
                if t.is_emergency:
                    obj_terms.append(-600 * (x[(g.id, t.id)] + w[(g.id, t.id)]))

                # Priority guests -> front row / priority zone / accessible
                if g.is_priority:
                    bonus = 0
                    if t.is_front_row:
                        bonus += 900
                    if t.is_priority_zone:
                        bonus += 600
                    if t.is_accessible:
                        bonus += 250
                    if bonus:
                        obj_terms.append(bonus * (x[(g.id, t.id)] + w[(g.id, t.id)]))
                else:
                    # Slight preference to leave front-row/priority tables for VIPs when not needed
                    if t.is_priority_zone:
                        obj_terms.append(-120 * (x[(g.id, t.id)] + w[(g.id, t.id)]))

                # Wheelchair parties -> accessible tables
                if g_wc[g.id] > 0 and t.is_accessible:
                    obj_terms.append(800 * (x[(g.id, t.id)] + w[(g.id, t.id)]))

        # Family grouping bonus: reward guests with same family_group_name sharing a table
        family_buckets: Dict[str, List[Guest]] = {}
        for g in guests_to_seat:
            key = (g.family_group_name or "").strip().lower()
            if key:
                family_buckets.setdefault(key, []).append(g)
        for _fam, members in family_buckets.items():
            if len(members) > 1:
                for i in range(len(members)):
                    for k in range(i + 1, len(members)):
                        g1, g2 = members[i], members[k]
                        for t in tables:
                            same_t = model.NewBoolVar(f"fam_{g1.id}_{g2.id}_{t.id}")
                            model.AddBoolAnd([y[(g1.id, t.id)], y[(g2.id, t.id)]]).OnlyEnforceIf(same_t)
                            model.AddBoolOr([y[(g1.id, t.id)].Not(), y[(g2.id, t.id)].Not()]).OnlyEnforceIf(same_t.Not())
                            obj_terms.append(1500 * same_t)

        model.Maximize(sum(obj_terms))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 5.0
        solver.parameters.num_search_workers = 4
        status = solver.Solve(model)

        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            for g in guests_to_seat:
                assigned_total = 0
                for t in tables:
                    reg_val = int(solver.Value(x[(g.id, t.id)]))
                    wc_val = int(solver.Value(w[(g.id, t.id)]))
                    if reg_val + wc_val > 0:
                        assignments.append((g.id, t.id, reg_val + wc_val, wc_val))
                        assigned_total += reg_val + wc_val
                if assigned_total < g.attendees_count:
                    unassigned_guests.append(g)
                    conflicts.append(
                        f"{g.full_name} ({g.attendees_count - assigned_total} of {g.attendees_count} seats unseated — insufficient matching capacity)."
                    )
        else:
            conflicts.append("OR-Tools solver could not find a feasible solution; applying constraint-safe fallback.")
            solver_name = "Constraint Greedy Fallback"

    # Greedy fallback if OR-Tools unavailable or solver returned non-feasible
    if not assignments and guests_to_seat and tables and solver_name == "Constraint Greedy Fallback":
        temp_wc = remaining_wc.copy()
        temp_reg = remaining_reg.copy()
        ordered_guests = sorted(
            guests_to_seat,
            key=lambda g: (0 if _guest_wc_count(g) > 0 else 1, 0 if g.is_priority else 1, -g.attendees_count),
        )
        for g in ordered_guests:
            need_wc = _guest_wc_count(g)
            need_reg = g.attendees_count - need_wc

            def score_table(t: VenueTable):
                can_fit_all = temp_wc[t.id] >= need_wc and temp_reg[t.id] >= need_reg
                return (
                    0 if can_fit_all else 1,
                    0 if not t.is_emergency else 1,
                    0 if (g.is_priority and (t.is_front_row or t.is_priority_zone)) else 1,
                    0 if (need_wc > 0 and t.is_accessible) else 1,
                    -(temp_reg[t.id] + temp_wc[t.id]),
                )

            ranked = sorted(tables, key=score_table)
            for t in ranked:
                take_wc = min(need_wc, temp_wc[t.id])
                take_reg = min(need_reg, temp_reg[t.id])
                if take_wc + take_reg > 0:
                    assignments.append((g.id, t.id, take_wc + take_reg, take_wc))
                    temp_wc[t.id] -= take_wc
                    temp_reg[t.id] -= take_reg
                    need_wc -= take_wc
                    need_reg -= take_reg
                if need_wc == 0 and need_reg == 0:
                    break
            if need_wc > 0 or need_reg > 0:
                unassigned_guests.append(g)
                conflicts.append(
                    f"{g.full_name} has {need_wc + need_reg} unseated attendee(s) (needs {need_wc} WC, {need_reg} standard)."
                )
    elif not tables and guests_to_seat:
        unassigned_guests = list(guests_to_seat)
        conflicts.append("No active healthy tables available for seating.")

    # Persist all seat reservations
    guest_map = {g.id: g for g in guests}
    table_map = {t.id: t for t in tables}
    member_offsets: Dict[int, int] = {}
    total_assigned_seats = 0

    for guest_id, table_id, total_cnt, wc_cnt in assignments:
        g = guest_map[guest_id]
        t = table_map[table_id]
        offset = member_offsets.get(guest_id, 0)
        _assign_guest_to_table(
            db=db,
            wedding_id=wedding_id,
            section=section,
            guest=g,
            table=t,
            count_to_seat=total_cnt,
            wc_to_seat=wc_cnt,
            assigned_by="EMERGENCY" if t.is_emergency else "AI_OR_TOOLS",
            locked=False,
            start_member_idx=offset,
        )
        member_offsets[guest_id] = offset + (total_cnt - wc_cnt)
        total_assigned_seats += total_cnt

    # Compute overflow & suggest emergency tables if needed (never auto-activate!)
    total_expected = sum(g.attendees_count for g in guests)
    total_seated = total_assigned_seats + already_locked_count
    overflow_count = max(0, total_expected - total_seated)

    suggestions_created = 0
    if overflow_count > 0:
        inactive_emergency = (
            db.query(VenueTable)
            .filter(
                VenueTable.wedding_id == wedding_id,
                VenueTable.event_section == section,
                VenueTable.is_emergency.is_(True),
                VenueTable.is_active.is_(False),
                VenueTable.condition.notin_(UNAVAILABLE_CONDITIONS),
            )
            .order_by(VenueTable.table_number.asc())
            .all()
        )
        remaining_overflow = overflow_count
        for et in inactive_emergency:
            if remaining_overflow <= 0:
                break
            exists_pending = (
                db.query(EmergencySuggestion)
                .filter(
                    EmergencySuggestion.wedding_id == wedding_id,
                    EmergencySuggestion.event_section == section,
                    EmergencySuggestion.table_id == et.id,
                    EmergencySuggestion.status == "PENDING",
                )
                .first()
            )
            if not exists_pending:
                db.add(
                    EmergencySuggestion(
                        wedding_id=wedding_id,
                        event_section=section,
                        table_id=et.id,
                        overflow_count=overflow_count,
                        seats_needed=min(remaining_overflow, et.capacity),
                        message=(
                            f"Overflow detected ({overflow_count} unseated guest(s)). "
                            f"Recommend activating emergency table {et.table_code} ({et.label}) with {et.capacity} seats."
                        ),
                        status="PENDING",
                    )
                )
                suggestions_created += 1
            remaining_overflow -= et.capacity

        if remaining_overflow > 0:
            exists_cap_alert = (
                db.query(EmergencySuggestion)
                .filter(
                    EmergencySuggestion.wedding_id == wedding_id,
                    EmergencySuggestion.event_section == section,
                    EmergencySuggestion.table_id.is_(None),
                    EmergencySuggestion.status == "PENDING",
                )
                .first()
            )
            if not exists_cap_alert:
                db.add(
                    EmergencySuggestion(
                        wedding_id=wedding_id,
                        event_section=section,
                        table_id=None,
                        overflow_count=overflow_count,
                        seats_needed=remaining_overflow,
                        message=(
                            f"CRITICAL CAPACITY ALERT: Even after emergency tables, venue is short by "
                            f"{remaining_overflow} physical seat(s). Please add an additional table or adjust guest count."
                        ),
                        status="PENDING",
                    )
                )
                suggestions_created += 1

    db.add(
        SeatingAuditLog(
            wedding_id=wedding_id,
            event_section=section,
            action="AI_ALLOCATION_RUN",
            actor=actor,
            details=(
                f"Engine={solver_name}. Seated {total_seated}/{total_expected} attendees "
                f"({already_locked_count} locked preserved, {overflow_count} overflow, {len(conflicts)} conflict(s))."
            ),
        )
    )
    db.commit()

    return {
        "engine": solver_name,
        "event_section": section,
        "total_expected_attendees": total_expected,
        "seated_count": total_seated,
        "newly_assigned_seats": total_assigned_seats,
        "locked_preserved_seats": already_locked_count,
        "overflow_count": overflow_count,
        "unassigned_guests": [
            {"id": g.id, "full_name": g.full_name, "attendees_count": g.attendees_count}
            for g in unassigned_guests
        ],
        "conflicts": conflicts,
        "emergency_suggestions_created": suggestions_created,
    }


def compute_damage_reassignment_plan(db: Session, wedding_id: int, damaged_table: VenueTable) -> dict:
    """
    Calculates a validated reassignment plan for all guests currently seated at a damaged table,
    WITHOUT actually moving them until the organiser approves.
    """
    affected_res = (
        db.query(SeatReservation)
        .filter(SeatReservation.table_id == damaged_table.id)
        .all()
    )
    if not affected_res:
        return {"table_code": damaged_table.table_code, "affected_guests": [], "can_fully_reassign": True, "unassignable_seats": 0}

    # Group reservations by guest
    by_guest: Dict[int, Dict[str, int]] = {}
    for r in affected_res:
        entry = by_guest.setdefault(r.guest_id, {"total": 0, "wc": 0})
        entry["total"] += 1
        if r.is_wheelchair_seat:
            entry["wc"] += 1

    # Healthy candidate tables in the same section
    candidates = (
        db.query(VenueTable)
        .filter(
            VenueTable.wedding_id == wedding_id,
            VenueTable.event_section == damaged_table.event_section,
            VenueTable.id != damaged_table.id,
            VenueTable.is_active.is_(True),
            VenueTable.condition.notin_(UNAVAILABLE_CONDITIONS),
        )
        .order_by(VenueTable.is_emergency.asc(), VenueTable.is_accessible.desc(), VenueTable.table_number.asc())
        .all()
    )

    free_wc = {}
    free_reg = {}
    for c in candidates:
        fw, fr = _table_free_seats(db, c)
        free_wc[c.id] = len(fw)
        free_reg[c.id] = len(fr)

    plan = []
    unassignable = 0

    for guest_id, counts in by_guest.items():
        guest = db.query(Guest).filter(Guest.id == guest_id).first()
        if not guest:
            continue
        need_wc = counts["wc"]
        need_reg = counts["total"] - need_wc

        # Sort by distance to damaged table & capacity fit
        ranked = sorted(
            candidates,
            key=lambda c: (
                0 if (free_wc[c.id] >= need_wc and free_reg[c.id] >= need_reg) else 1,
                0 if not c.is_emergency else 1,
                _distance(damaged_table, c),
            ),
        )
        target = None
        for c in ranked:
            if free_wc[c.id] >= need_wc and free_reg[c.id] >= need_reg:
                target = c
                break

        if target:
            free_wc[target.id] -= need_wc
            free_reg[target.id] -= need_reg
            plan.append(
                {
                    "guest_id": guest.id,
                    "guest_name": guest.full_name,
                    "seats_moving": counts["total"],
                    "wheelchair_seats": need_wc,
                    "from_table_id": damaged_table.id,
                    "from_table_code": damaged_table.table_code,
                    "target_table_id": target.id,
                    "target_table_code": target.table_code,
                    "target_table_label": target.label,
                    "status": "READY",
                }
            )
        else:
            unassignable += counts["total"]
            plan.append(
                {
                    "guest_id": guest.id,
                    "guest_name": guest.full_name,
                    "seats_moving": counts["total"],
                    "wheelchair_seats": need_wc,
                    "from_table_id": damaged_table.id,
                    "from_table_code": damaged_table.table_code,
                    "target_table_id": None,
                    "target_table_code": None,
                    "target_table_label": "No matching seat available — activate emergency table",
                    "status": "NEEDS_EMERGENCY",
                }
            )

    return {
        "table_id": damaged_table.id,
        "table_code": damaged_table.table_code,
        "affected_guests": plan,
        "can_fully_reassign": unassignable == 0,
        "unassignable_seats": unassignable,
    }


def validate_and_move_guest(
    db: Session,
    wedding_id: int,
    section: str,
    guest_id: int,
    from_table_id: int,
    to_table_id: int,
    actor: str = "Organiser",
) -> dict:
    guest = db.query(Guest).filter(Guest.id == guest_id, Guest.wedding_id == wedding_id).first()
    if not guest:
        raise ValueError("Guest not found.")
    to_table = (
        db.query(VenueTable)
        .filter(
            VenueTable.id == to_table_id,
            VenueTable.wedding_id == wedding_id,
            VenueTable.event_section == section,
        )
        .first()
    )
    if not to_table:
        raise ValueError("Target table not found.")
    if not to_table.is_active:
        raise ValueError(f"Table {to_table.table_code} is inactive (approve emergency activation first).")
    if to_table.condition in UNAVAILABLE_CONDITIONS:
        raise ValueError(f"Cannot move to {to_table.table_code}: table is currently {to_table.condition}.")

    moving_res = (
        db.query(SeatReservation)
        .filter(
            SeatReservation.wedding_id == wedding_id,
            SeatReservation.event_section == section,
            SeatReservation.guest_id == guest_id,
            SeatReservation.table_id == from_table_id,
        )
        .all()
    )
    if not moving_res:
        raise ValueError("Guest has no seats assigned at the source table.")

    wc_needed = sum(1 for r in moving_res if r.is_wheelchair_seat)
    reg_needed = len(moving_res) - wc_needed
    free_wc, free_reg = _table_free_seats(db, to_table)

    if len(free_wc) < wc_needed:
        raise ValueError(
            f"Table {to_table.table_code} only has {len(free_wc)} free wheelchair space(s); needs {wc_needed}."
        )
    if len(free_reg) < reg_needed:
        raise ValueError(
            f"Table {to_table.table_code} only has {len(free_reg)} free standard seat(s); needs {reg_needed}."
        )

    from_table = db.query(VenueTable).filter(VenueTable.id == from_table_id).first()
    old_code = from_table.table_code if from_table else str(from_table_id)

    for r in moving_res:
        db.delete(r)
    db.flush()

    created = _assign_guest_to_table(
        db=db,
        wedding_id=wedding_id,
        section=section,
        guest=guest,
        table=to_table,
        count_to_seat=wc_needed + reg_needed,
        wc_to_seat=wc_needed,
        assigned_by="MANUAL",
        locked=True,
    )
    if from_table:
        update_table_condition_occupancy(db, from_table)

    db.add(
        SeatingAuditLog(
            wedding_id=wedding_id,
            event_section=section,
            action="MANUAL_MOVE",
            actor=actor,
            details=f"Moved {guest.full_name} ({len(created)} seats, {wc_needed} WC) from {old_code} to {to_table.table_code}.",
        )
    )
    db.commit()
    return {"moved_seats": len(created), "from_table": old_code, "to_table": to_table.table_code}
