from __future__ import annotations

import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth import get_current_organiser
from ..database import get_db
from ..models import (
    EventSection,
    Guest,
    Seat,
    SeatReservation,
    SeatingAuditLog,
    TableCondition,
    TableConditionReport,
    VenueTable,
)
from ..schemas import (
    ReassignApproveRequest,
    TableConditionUpdateRequest,
    TableCreateRequest,
    TableUpdateRequest,
)
from ..seating_engine import (
    UNAVAILABLE_CONDITIONS,
    _assign_guest_to_table,
    compute_damage_reassignment_plan,
    sync_table_seats,
    update_table_condition_occupancy,
)

router = APIRouter(prefix="/api/tables", tags=["Tables & Damage Monitoring"])


def serialize_table(db: Session, t: VenueTable) -> dict:
    seats_out = []
    assigned_guests_map: dict[int, dict] = {}
    res_list = db.query(SeatReservation).filter(SeatReservation.table_id == t.id).all()
    res_by_seat = {r.seat_id: r for r in res_list}

    for s in sorted(t.seats, key=lambda item: item.seat_number):
        r = res_by_seat.get(s.id)
        if r:
            g = r.guest
            if g.id not in assigned_guests_map:
                assigned_guests_map[g.id] = {
                    "guest_id": g.id,
                    "full_name": g.full_name,
                    "invitation_id": g.invitation_id,
                    "mobile_number": g.mobile_number,
                    "is_priority": g.is_priority,
                    "attendance_status": g.attendance_status,
                    "family_group_name": g.family_group_name,
                    "seats": [],
                    "is_locked": r.is_locked,
                }
            assigned_guests_map[g.id]["seats"].append(
                {
                    "seat_id": s.id,
                    "seat_number": s.seat_number,
                    "seat_label": s.seat_label,
                    "is_wheelchair_seat": r.is_wheelchair_seat,
                    "occupant_name": r.occupant_name,
                }
            )
        seats_out.append(
            {
                "id": s.id,
                "seat_number": s.seat_number,
                "seat_label": s.seat_label,
                "seat_type": s.seat_type,
                "is_reserved_wheelchair": s.is_reserved_wheelchair,
                "is_occupied": r is not None,
                "occupant_name": r.occupant_name if r else None,
                "guest_id": r.guest_id if r else None,
                "is_locked": r.is_locked if r else False,
            }
        )

    wc_occupied = sum(1 for r in res_list if r.is_wheelchair_seat)
    wc_reserved = sum(1 for s in t.seats if s.is_reserved_wheelchair)
    occupied_count = len(res_list)

    return {
        "id": t.id,
        "event_section": t.event_section,
        "table_number": t.table_number,
        "table_code": t.table_code,
        "label": t.label,
        "zone": t.zone,
        "capacity": t.capacity,
        "wheelchair_slots": t.wheelchair_slots,
        "wheelchair_reserved_free": max(0, wc_reserved - wc_occupied),
        "occupied_count": occupied_count,
        "available_count": max(0, t.capacity - occupied_count),
        "is_front_row": t.is_front_row,
        "is_priority_zone": t.is_priority_zone,
        "is_accessible": t.is_accessible,
        "is_emergency": t.is_emergency,
        "is_active": t.is_active,
        "condition": t.condition,
        "condition_note": t.condition_note,
        "pos_x": t.pos_x,
        "pos_y": t.pos_y,
        "shape": t.shape,
        "seats": seats_out,
        "assigned_guests": list(assigned_guests_map.values()),
    }


@router.get("")
def list_tables(
    event_section: str = Query(EventSection.RECEPTION.value),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    tables = (
        db.query(VenueTable)
        .filter(VenueTable.wedding_id == wedding.id, VenueTable.event_section == event_section.upper())
        .order_by(VenueTable.is_emergency.asc(), VenueTable.table_number.asc())
        .all()
    )
    return [serialize_table(db, t) for t in tables]


@router.post("")
def create_table(
    payload: TableCreateRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    section = payload.event_section.upper()
    prefix = "R" if section == EventSection.RECEPTION.value else "M"
    existing = (
        db.query(VenueTable)
        .filter(VenueTable.wedding_id == wedding.id, VenueTable.event_section == section)
        .all()
    )
    next_num = max((t.table_number for t in existing), default=0) + 1
    code = f"{prefix}-E{next_num}" if payload.is_emergency else f"{prefix}-T{next_num}"

    t = VenueTable(
        wedding_id=wedding.id,
        event_section=section,
        table_number=next_num,
        table_code=code,
        label=payload.label.strip(),
        zone=payload.zone.strip(),
        capacity=payload.capacity,
        wheelchair_slots=payload.wheelchair_slots,
        is_front_row=payload.is_front_row,
        is_priority_zone=payload.is_priority_zone,
        is_accessible=payload.is_accessible or payload.wheelchair_slots > 0,
        is_emergency=payload.is_emergency,
        is_active=not payload.is_emergency,  # emergency tables await explicit approval unless activated
        condition=TableCondition.AVAILABLE.value,
        shape=payload.shape.upper(),
        pos_x=payload.pos_x,
        pos_y=payload.pos_y,
    )
    db.add(t)
    db.flush()
    sync_table_seats(db, t)
    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=section,
            action="TABLE_CREATED",
            actor=organiser.full_name,
            details=f"Created table {t.table_code} ({t.label}, {t.capacity} seats, WC={t.wheelchair_slots}).",
        )
    )
    db.commit()
    db.refresh(t)
    return serialize_table(db, t)


@router.put("/{table_id}")
def update_table(
    table_id: int,
    payload: TableUpdateRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    table = db.query(VenueTable).filter(VenueTable.id == table_id, VenueTable.wedding_id == wedding.id).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    data = payload.model_dump(exclude_unset=True)
    if "capacity" in data:
        occ = db.query(SeatReservation).filter(SeatReservation.table_id == table.id).count()
        if data["capacity"] < occ:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot reduce capacity below {occ} currently assigned guest seat(s).",
            )
    for k, v in data.items():
        setattr(table, k, v)
    sync_table_seats(db, table)
    update_table_condition_occupancy(db, table)
    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=table.event_section,
            action="TABLE_UPDATED",
            actor=organiser.full_name,
            details=f"Updated {table.table_code}: {', '.join(data.keys())}.",
        )
    )
    db.commit()
    db.refresh(table)
    return serialize_table(db, table)


@router.post("/{table_id}/condition")
def update_table_condition(
    table_id: int,
    payload: TableConditionUpdateRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    table = db.query(VenueTable).filter(VenueTable.id == table_id, VenueTable.wedding_id == wedding.id).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    new_cond = payload.condition.upper()
    valid = {c.value for c in TableCondition}
    if new_cond not in valid:
        raise HTTPException(status_code=400, detail=f"Invalid condition. Must be one of {sorted(valid)}")

    prev_cond = table.condition
    table.condition = new_cond
    table.condition_note = payload.reason.strip()
    sync_table_seats(db, table)

    affected_count = db.query(SeatReservation).filter(SeatReservation.table_id == table.id).count()
    reassignment_plan = None
    report = None

    if new_cond in UNAVAILABLE_CONDITIONS:
        # DO NOT move guests automatically — compute validated plan and wait for approval!
        reassignment_plan = compute_damage_reassignment_plan(db, wedding.id, table)
        report = TableConditionReport(
            wedding_id=wedding.id,
            table_id=table.id,
            event_section=table.event_section,
            previous_condition=prev_cond,
            new_condition=new_cond,
            reason=payload.reason.strip() or f"Marked {new_cond.replace('_', ' ').title()}",
            reported_by=payload.reported_by or organiser.full_name,
            affected_guests_count=affected_count,
            status="OPEN" if affected_count > 0 else "RESOLVED",
            recommended_plan_json=json.dumps(reassignment_plan),
        )
        db.add(report)
        db.add(
            SeatingAuditLog(
                wedding_id=wedding.id,
                event_section=table.event_section,
                action="TABLE_CONDITION_ALERT",
                actor=payload.reported_by or organiser.full_name,
                details=(
                    f"ALERT: Table {table.table_code} marked {new_cond}. "
                    f"{affected_count} seated guest(s) await validated reassignment approval."
                ),
            )
        )
    else:
        # Resolve any open reports on this table
        open_reports = (
            db.query(TableConditionReport)
            .filter(TableConditionReport.table_id == table.id, TableConditionReport.status == "OPEN")
            .all()
        )
        for r in open_reports:
            r.status = "RESOLVED"
            r.resolved_at = datetime.now(timezone.utc)
        update_table_condition_occupancy(db, table)
        db.add(
            SeatingAuditLog(
                wedding_id=wedding.id,
                event_section=table.event_section,
                action="TABLE_RESTORED",
                actor=payload.reported_by or organiser.full_name,
                details=f"Table {table.table_code} restored to {table.condition}.",
            )
        )

    db.commit()
    db.refresh(table)
    return {
        "table": serialize_table(db, table),
        "alert_created": report is not None,
        "reassignment_plan": reassignment_plan,
        "report_id": report.id if report else None,
    }


@router.get("/damage-reports")
def list_damage_reports(
    event_section: str = Query(None),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    q = db.query(TableConditionReport).filter(TableConditionReport.wedding_id == wedding.id)
    if event_section:
        q = q.filter(TableConditionReport.event_section == event_section.upper())
    reports = q.order_by(TableConditionReport.created_at.desc()).all()

    out = []
    for r in reports:
        tbl = r.table
        # Recompute live plan if still open
        live_plan = compute_damage_reassignment_plan(db, wedding.id, tbl) if r.status == "OPEN" else (
            json.loads(r.recommended_plan_json) if r.recommended_plan_json else None
        )
        out.append(
            {
                "id": r.id,
                "table_id": tbl.id,
                "table_code": tbl.table_code,
                "table_label": tbl.label,
                "event_section": r.event_section,
                "previous_condition": r.previous_condition,
                "new_condition": r.new_condition,
                "reason": r.reason,
                "reported_by": r.reported_by,
                "affected_guests_count": r.affected_guests_count,
                "status": r.status,
                "recommended_plan": live_plan,
                "created_at": r.created_at.isoformat(),
                "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
            }
        )
    return out


@router.post("/{table_id}/approve-reassignment")
def approve_damage_reassignment(
    table_id: int,
    payload: ReassignApproveRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    """Validate and execute approved reassignment from a damaged table."""
    organiser, wedding = auth
    damaged_table = (
        db.query(VenueTable)
        .filter(VenueTable.id == table_id, VenueTable.wedding_id == wedding.id)
        .first()
    )
    if not damaged_table:
        raise HTTPException(status_code=404, detail="Table not found")

    plan = compute_damage_reassignment_plan(db, wedding.id, damaged_table)
    if not plan["can_fully_reassign"]:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Cannot safely move all guests yet: {plan['unassignable_seats']} seat(s) have no matching "
                "healthy capacity. Please approve an emergency table first."
            ),
        )

    moved_total = 0
    details_parts = []
    for item in plan["affected_guests"]:
        if not item["target_table_id"]:
            continue
        guest = db.query(Guest).filter(Guest.id == item["guest_id"]).first()
        target = db.query(VenueTable).filter(VenueTable.id == item["target_table_id"]).first()
        if not guest or not target:
            continue

        old_res = (
            db.query(SeatReservation)
            .filter(SeatReservation.table_id == damaged_table.id, SeatReservation.guest_id == guest.id)
            .all()
        )
        wc_cnt = sum(1 for r in old_res if r.is_wheelchair_seat)
        tot_cnt = len(old_res)
        for r in old_res:
            db.delete(r)
        db.flush()

        _assign_guest_to_table(
            db=db,
            wedding_id=wedding.id,
            section=damaged_table.event_section,
            guest=guest,
            table=target,
            count_to_seat=tot_cnt,
            wc_to_seat=wc_cnt,
            assigned_by="DAMAGE_REASSIGN",
            locked=True,
        )
        moved_total += tot_cnt
        details_parts.append(f"{guest.full_name} ({tot_cnt}) -> {target.table_code}")

    open_reports = (
        db.query(TableConditionReport)
        .filter(TableConditionReport.table_id == damaged_table.id, TableConditionReport.status == "OPEN")
        .all()
    )
    for r in open_reports:
        r.status = "REASSIGNED"
        r.resolved_at = datetime.now(timezone.utc)

    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=damaged_table.event_section,
            action="DAMAGE_REASSIGNMENT_APPROVED",
            actor=organiser.full_name,
            details=f"Approved reassignment of {moved_total} seat(s) from {damaged_table.table_code}: {'; '.join(details_parts)}.",
        )
    )
    db.commit()
    return {"status": "reassigned", "moved_seats": moved_total, "moves": details_parts}


@router.delete("/{table_id}")
def delete_table(
    table_id: int,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    table = db.query(VenueTable).filter(VenueTable.id == table_id, VenueTable.wedding_id == wedding.id).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    occ = db.query(SeatReservation).filter(SeatReservation.table_id == table.id).count()
    if occ > 0:
        raise HTTPException(status_code=400, detail="Cannot delete a table with assigned guests. Reassign them first.")
    code = table.table_code
    sec = table.event_section
    db.delete(table)
    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=sec,
            action="TABLE_DELETED",
            actor=organiser.full_name,
            details=f"Deleted empty table {code}.",
        )
    )
    db.commit()
    return {"status": "deleted"}
