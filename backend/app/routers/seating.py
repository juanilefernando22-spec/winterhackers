from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth import get_current_organiser
from ..database import get_db
from ..models import (
    AttendanceStatus,
    EmergencySuggestion,
    EventSection,
    Guest,
    Seat,
    SeatReservation,
    SeatingAuditLog,
    VenueTable,
)
from ..schemas import (
    EmergencyDecisionRequest,
    ManualAssignRequest,
    MoveGuestRequest,
    RunAllocationRequest,
)
from ..seating_engine import (
    UNAVAILABLE_CONDITIONS,
    _assign_guest_to_table,
    _guest_wc_count,
    _table_free_seats,
    run_ai_seating_allocation,
    update_table_condition_occupancy,
    validate_and_move_guest,
)

router = APIRouter(prefix="/api/seating", tags=["AI Seating Allocation & Overflow"])


@router.post("/allocate")
def run_allocation(
    payload: RunAllocationRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    section = payload.event_section.upper()
    if section not in (EventSection.RECEPTION.value, EventSection.MARRIAGE.value):
        raise HTTPException(status_code=400, detail="Invalid event section")
    return run_ai_seating_allocation(
        db=db,
        wedding_id=wedding.id,
        section=section,
        preserve_locked=payload.preserve_locked,
        include_active_emergency=payload.include_active_emergency,
        actor=organiser.full_name,
    )


@router.post("/manual-assign")
def manual_assign(
    payload: ManualAssignRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    section = payload.event_section.upper()
    guest = db.query(Guest).filter(Guest.id == payload.guest_id, Guest.wedding_id == wedding.id).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found")

    table = (
        db.query(VenueTable)
        .filter(
            VenueTable.id == payload.target_table_id,
            VenueTable.wedding_id == wedding.id,
            VenueTable.event_section == section,
        )
        .first()
    )
    if not table:
        raise HTTPException(status_code=404, detail="Target table not found")
    if not table.is_active:
        raise HTTPException(status_code=400, detail=f"Table {table.table_code} is inactive. Activate it first.")
    if table.condition in UNAVAILABLE_CONDITIONS:
        raise HTTPException(status_code=400, detail=f"Table {table.table_code} is {table.condition} and cannot be used.")

    # Remove guest's previous assignments in this section before assigning
    old_res = (
        db.query(SeatReservation)
        .filter(SeatReservation.guest_id == guest.id, SeatReservation.event_section == section)
        .all()
    )
    old_tables = {r.table for r in old_res}
    for r in old_res:
        db.delete(r)
    db.flush()
    for ot in old_tables:
        update_table_condition_occupancy(db, ot)

    wc_needed = _guest_wc_count(guest)
    reg_needed = guest.attendees_count - wc_needed
    free_wc, free_reg = _table_free_seats(db, table)

    if len(free_wc) < wc_needed or len(free_reg) < reg_needed:
        # Suggest alternative healthy tables with enough room
        alternatives = []
        healthy = (
            db.query(VenueTable)
            .filter(
                VenueTable.wedding_id == wedding.id,
                VenueTable.event_section == section,
                VenueTable.is_active.is_(True),
                VenueTable.condition.notin_(UNAVAILABLE_CONDITIONS),
                VenueTable.id != table.id,
            )
            .all()
        )
        for ht in healthy:
            fw, fr = _table_free_seats(db, ht)
            if len(fw) >= wc_needed and len(fr) >= reg_needed:
                alternatives.append(
                    {"id": ht.id, "table_code": ht.table_code, "label": ht.label, "free_regular": len(fr), "free_wc": len(fw)}
                )
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "message": (
                    f"Conflict prevented: {table.table_code} only has {len(free_reg)} standard & {len(free_wc)} wheelchair "
                    f"free seats; {guest.full_name} needs {reg_needed} standard & {wc_needed} wheelchair."
                ),
                "suggested_alternatives": alternatives[:4],
            },
        )

    created = _assign_guest_to_table(
        db=db,
        wedding_id=wedding.id,
        section=section,
        guest=guest,
        table=table,
        count_to_seat=guest.attendees_count,
        wc_to_seat=wc_needed,
        assigned_by="MANUAL",
        locked=payload.lock_assignment,
    )
    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=section,
            action="MANUAL_ASSIGN",
            actor=organiser.full_name,
            details=f"Manually assigned {guest.full_name} ({len(created)} seats, {wc_needed} WC) to {table.table_code}.",
        )
    )
    db.commit()
    return {
        "status": "assigned",
        "guest_id": guest.id,
        "table_code": table.table_code,
        "seat_count": len(created),
        "locked": payload.lock_assignment,
    }


@router.post("/move-guest")
def move_guest(
    payload: MoveGuestRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    try:
        return validate_and_move_guest(
            db=db,
            wedding_id=wedding.id,
            section=payload.event_section.upper(),
            guest_id=payload.guest_id,
            from_table_id=payload.from_table_id,
            to_table_id=payload.to_table_id,
            actor=organiser.full_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.get("/emergency-status")
def get_emergency_status(
    event_section: str = Query(EventSection.RECEPTION.value),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    section = event_section.upper()
    guests = [
        g for g in db.query(Guest).filter(Guest.wedding_id == wedding.id).all()
        if (g.attending_reception if section == EventSection.RECEPTION.value else g.attending_marriage)
        and (g.attendance_status if section == EventSection.RECEPTION.value else g.marriage_attendance_status)
        != AttendanceStatus.CANCELLED.value
    ]
    total_expected = sum(g.attendees_count for g in guests)

    tables = (
        db.query(VenueTable)
        .filter(VenueTable.wedding_id == wedding.id, VenueTable.event_section == section)
        .all()
    )
    normal_healthy = [t for t in tables if not t.is_emergency and t.is_active and t.condition not in UNAVAILABLE_CONDITIONS]
    active_em = [t for t in tables if t.is_emergency and t.is_active and t.condition not in UNAVAILABLE_CONDITIONS]
    inactive_em = [t for t in tables if t.is_emergency and not t.is_active and t.condition not in UNAVAILABLE_CONDITIONS]

    normal_cap = sum(t.capacity for t in normal_healthy)
    active_em_cap = sum(t.capacity for t in active_em)
    reserve_em_cap = sum(t.capacity for t in inactive_em)
    occupied = (
        db.query(SeatReservation)
        .filter(SeatReservation.wedding_id == wedding.id, SeatReservation.event_section == section)
        .count()
    )

    overflow_over_normal = max(0, total_expected - normal_cap)
    overflow_over_active = max(0, total_expected - (normal_cap + active_em_cap))
    venue_shortfall = max(0, total_expected - (normal_cap + active_em_cap + reserve_em_cap))

    suggestions = (
        db.query(EmergencySuggestion)
        .filter(EmergencySuggestion.wedding_id == wedding.id, EmergencySuggestion.event_section == section)
        .order_by(EmergencySuggestion.created_at.desc())
        .all()
    )
    return {
        "event_section": section,
        "total_expected_attendees": total_expected,
        "normal_capacity": normal_cap,
        "active_emergency_capacity": active_em_cap,
        "reserve_emergency_capacity": reserve_em_cap,
        "occupied_seats": occupied,
        "overflow_over_normal": overflow_over_normal,
        "overflow_over_active": overflow_over_active,
        "venue_shortfall": venue_shortfall,
        "unseated_count": max(0, total_expected - occupied),
        "emergency_tables": [
            {
                "id": t.id,
                "table_code": t.table_code,
                "label": t.label,
                "capacity": t.capacity,
                "wheelchair_slots": t.wheelchair_slots,
                "is_active": t.is_active,
                "condition": t.condition,
                "occupied": db.query(SeatReservation).filter(SeatReservation.table_id == t.id).count(),
            }
            for t in (active_em + inactive_em)
        ],
        "suggestions": [
            {
                "id": s.id,
                "table_id": s.table_id,
                "overflow_count": s.overflow_count,
                "seats_needed": s.seats_needed,
                "message": s.message,
                "status": s.status,
                "created_at": s.created_at.isoformat(),
                "decided_at": s.decided_at.isoformat() if s.decided_at else None,
            }
            for s in suggestions
        ],
    }


@router.post("/emergency-suggestions/{suggestion_id}/decide")
def decide_emergency_suggestion(
    suggestion_id: int,
    payload: EmergencyDecisionRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    sugg = (
        db.query(EmergencySuggestion)
        .filter(EmergencySuggestion.id == suggestion_id, EmergencySuggestion.wedding_id == wedding.id)
        .first()
    )
    if not sugg:
        raise HTTPException(status_code=404, detail="Suggestion not found")

    decision = payload.decision.upper()
    if decision not in ("APPROVED", "REJECTED"):
        raise HTTPException(status_code=400, detail="Decision must be APPROVED or REJECTED")

    sugg.status = decision
    sugg.decided_at = datetime.now(timezone.utc)

    activated_code = None
    if decision == "APPROVED" and sugg.table_id:
        et = db.query(VenueTable).filter(VenueTable.id == sugg.table_id).first()
        if et:
            et.is_active = True
            for seat in et.seats:
                seat.is_available = True
            activated_code = et.table_code

    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=sugg.event_section,
            action=f"EMERGENCY_{decision}",
            actor=organiser.full_name,
            details=f"{decision} emergency suggestion #{sugg.id}" + (f" (activated {activated_code})" if activated_code else ""),
        )
    )
    db.commit()

    # If approved, re-run AI seating preserving locked assignments to fill the newly activated table
    allocation = None
    if decision == "APPROVED" and activated_code:
        allocation = run_ai_seating_allocation(
            db=db,
            wedding_id=wedding.id,
            section=sugg.event_section,
            preserve_locked=True,
            include_active_emergency=True,
            actor=organiser.full_name,
        )
    return {"status": decision, "activated_table": activated_code, "allocation": allocation}


@router.post("/emergency-tables/{table_id}/toggle")
def toggle_emergency_table(
    table_id: int,
    activate: bool = Query(True),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    et = (
        db.query(VenueTable)
        .filter(VenueTable.id == table_id, VenueTable.wedding_id == wedding.id, VenueTable.is_emergency.is_(True))
        .first()
    )
    if not et:
        raise HTTPException(status_code=404, detail="Emergency table not found")

    if not activate:
        occ = db.query(SeatReservation).filter(SeatReservation.table_id == et.id).count()
        if occ > 0:
            raise HTTPException(status_code=400, detail=f"Cannot close {et.table_code}: {occ} seat(s) currently assigned.")

    et.is_active = activate
    for seat in et.seats:
        seat.is_available = activate
    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=et.event_section,
            action="EMERGENCY_TABLE_ACTIVATED" if activate else "EMERGENCY_TABLE_CLOSED",
            actor=organiser.full_name,
            details=f"{'Activated' if activate else 'Closed'} emergency table {et.table_code} ({et.capacity} seats).",
        )
    )
    db.commit()
    return {"status": "ok", "table_code": et.table_code, "is_active": et.is_active}


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    logs = (
        db.query(SeatingAuditLog)
        .filter(SeatingAuditLog.wedding_id == wedding.id)
        .order_by(SeatingAuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": l.id,
            "event_section": l.event_section,
            "action": l.action,
            "actor": l.actor,
            "details": l.details,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
