from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth import generate_registration_id, get_current_organiser
from ..database import get_db
from ..models import (
    AccessibilityRequirement,
    AttendanceLog,
    AttendanceStatus,
    EventSection,
    Guest,
    SeatReservation,
    SeatingAuditLog,
)
from ..qr_service import build_qr_payload, generate_qr_data_url
from ..schemas import GuestCreateWalkIn, GuestPriorityRequest, GuestUpdateRequest
from ..seating_engine import update_table_condition_occupancy

router = APIRouter(prefix="/api/guests", tags=["Guests"])


def serialize_guest(g: Guest, section: str = EventSection.RECEPTION.value, include_qr: bool = False, wedding_code: str = "") -> dict:
    acc = g.accessibility
    sec_res = [r for r in g.reservations if r.event_section == section]
    tables_map: dict[int, dict] = {}
    for r in sec_res:
        tbl = r.table
        if tbl.id not in tables_map:
            tables_map[tbl.id] = {
                "table_id": tbl.id,
                "table_code": tbl.table_code,
                "table_label": tbl.label,
                "zone": tbl.zone,
                "seats": [],
                "is_locked": r.is_locked,
            }
        tables_map[tbl.id]["seats"].append(
            {"seat_id": r.seat_id, "seat_number": r.seat.seat_number, "is_wheelchair": r.is_wheelchair_seat}
        )

    out = {
        "id": g.id,
        "registration_id": g.registration_id,
        "invitation_id": g.invitation_id,
        "full_name": g.full_name,
        "mobile_number": g.mobile_number,
        "email": g.email,
        "attendees_count": g.attendees_count,
        "family_members_count": g.family_members_count,
        "family_group_name": g.family_group_name,
        "attending_reception": g.attending_reception,
        "attending_marriage": g.attending_marriage,
        "food_preference": g.food_preference,
        "seating_preference": g.seating_preference,
        "is_priority": g.is_priority,
        "priority_reason": g.priority_reason,
        "attendance_status": g.attendance_status,
        "marriage_attendance_status": g.marriage_attendance_status,
        "actual_arrived_count": g.actual_arrived_count,
        "checked_in_at": g.checked_in_at.isoformat() if g.checked_in_at else None,
        "is_walk_in": g.is_walk_in,
        "notes": g.notes,
        "accessibility": {
            "requires_accessibility": acc.requires_accessibility if acc else False,
            "wheelchair_users_count": acc.wheelchair_users_count if acc else 0,
            "assistance_needed_count": acc.assistance_needed_count if acc else 0,
            "affected_guest_names": acc.affected_guest_names if acc else "",
            "additional_requirements": acc.additional_requirements if acc else "",
        },
        "assigned_tables": list(tables_map.values()),
        "assigned_seats_count": len(sec_res),
        "created_at": g.created_at.isoformat(),
    }
    if include_qr and wedding_code:
        payload = build_qr_payload(g.registration_id, wedding_code, g.qr_token)
        out["qr_payload"] = payload
        out["qr_data_url"] = generate_qr_data_url(payload)
    return out


@router.get("")
def list_guests(
    event_section: str = Query(EventSection.RECEPTION.value),
    search: Optional[str] = Query(None),
    attendance: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    wheelchair: Optional[str] = Query(None),
    sort_by: str = Query("name"),
    sort_dir: str = Query("asc"),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    section = event_section.upper()
    guests = db.query(Guest).filter(Guest.wedding_id == wedding.id).all()

    if section == EventSection.MARRIAGE.value:
        guests = [g for g in guests if g.attending_marriage]

    if search:
        q = search.strip().lower()
        guests = [
            g for g in guests
            if q in g.full_name.lower()
            or q in g.invitation_id.lower()
            or q in g.registration_id.lower()
            or q in g.mobile_number.lower()
            or q in (g.family_group_name or "").lower()
        ]
    if attendance and attendance.upper() != "ALL":
        att_u = attendance.upper()
        if section == EventSection.MARRIAGE.value:
            guests = [g for g in guests if g.marriage_attendance_status == att_u]
        else:
            guests = [g for g in guests if g.attendance_status == att_u]
    if priority and priority.upper() != "ALL":
        want = priority.upper() == "YES"
        guests = [g for g in guests if g.is_priority == want]
    if wheelchair and wheelchair.upper() != "ALL":
        want = wheelchair.upper() == "YES"
        guests = [
            g for g in guests
            if bool(g.accessibility and g.accessibility.requires_accessibility) == want
        ]

    reverse = sort_dir.lower() == "desc"
    if sort_by == "attendees":
        guests.sort(key=lambda g: g.attendees_count, reverse=reverse)
    elif sort_by == "priority":
        guests.sort(key=lambda g: (0 if g.is_priority else 1, g.full_name.lower()), reverse=reverse)
    elif sort_by == "wheelchair":
        guests.sort(
            key=lambda g: (g.accessibility.wheelchair_users_count if g.accessibility else 0),
            reverse=reverse,
        )
    elif sort_by == "status":
        guests.sort(key=lambda g: g.attendance_status, reverse=reverse)
    elif sort_by == "created":
        guests.sort(key=lambda g: g.created_at, reverse=reverse)
    else:
        guests.sort(key=lambda g: g.full_name.lower(), reverse=reverse)

    return [serialize_guest(g, section=section) for g in guests]


@router.get("/{guest_id}")
def get_guest_detail(
    guest_id: int,
    event_section: str = Query(EventSection.RECEPTION.value),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    guest = db.query(Guest).filter(Guest.id == guest_id, Guest.wedding_id == wedding.id).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found")
    return serialize_guest(guest, section=event_section.upper(), include_qr=True, wedding_code=wedding.organiser_code)


@router.post("/walk-in")
def add_walk_in_guest(
    payload: GuestCreateWalkIn,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    mobile = "".join(ch for ch in payload.mobile_number if ch.isdigit() or ch == "+").strip()
    if not mobile:
        raise HTTPException(status_code=400, detail="Valid mobile number required")

    dup_mob = db.query(Guest).filter(Guest.wedding_id == wedding.id, Guest.mobile_number == mobile).first()
    if dup_mob:
        raise HTTPException(status_code=409, detail="A guest with this mobile number already exists.")

    inv_id = (payload.invitation_id or f"WLK-{secrets.token_hex(3).upper()}").strip().upper()
    reg_id = generate_registration_id(wedding.organiser_code)
    now = datetime.now(timezone.utc)

    guest = Guest(
        wedding_id=wedding.id,
        registration_id=reg_id,
        invitation_id=inv_id,
        full_name=payload.full_name.strip(),
        mobile_number=mobile,
        attendees_count=payload.attendees_count,
        family_members_count=payload.family_members_count,
        family_group_name=payload.family_group_name.strip(),
        attending_reception=payload.attending_reception,
        attending_marriage=payload.attending_marriage,
        food_preference=payload.food_preference,
        seating_preference=payload.seating_preference,
        is_priority=payload.is_priority,
        priority_reason=payload.priority_reason,
        is_walk_in=payload.is_walk_in,
        attendance_status=AttendanceStatus.WALK_IN.value if payload.auto_check_in else AttendanceStatus.EXPECTED.value,
        checked_in_at=now if payload.auto_check_in else None,
        actual_arrived_count=payload.attendees_count if payload.auto_check_in else 0,
        qr_token=secrets.token_urlsafe(24),
    )
    db.add(guest)
    db.flush()

    db.add(
        AccessibilityRequirement(
            guest_id=guest.id,
            requires_accessibility=payload.requires_accessibility,
            wheelchair_users_count=payload.wheelchair_users_count if payload.requires_accessibility else 0,
            assistance_needed_count=payload.assistance_needed_count if payload.requires_accessibility else 0,
            affected_guest_names=payload.affected_guest_names,
            additional_requirements=payload.additional_requirements,
        )
    )
    if payload.auto_check_in:
        db.add(
            AttendanceLog(
                wedding_id=wedding.id,
                guest_id=guest.id,
                event_section=EventSection.RECEPTION.value,
                method="WALK_IN",
                arrived_count=payload.attendees_count,
                staff_name=organiser.full_name,
                notes="Added as walk-in guest",
            )
        )
    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=EventSection.RECEPTION.value,
            action="WALK_IN_ADDED",
            actor=organiser.full_name,
            details=f"Added walk-in/additional guest {guest.full_name} ({guest.attendees_count} attendees).",
        )
    )
    db.commit()
    db.refresh(guest)
    return serialize_guest(guest, include_qr=True, wedding_code=wedding.organiser_code)


@router.put("/{guest_id}")
def update_guest(
    guest_id: int,
    payload: GuestUpdateRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    guest = db.query(Guest).filter(Guest.id == guest_id, Guest.wedding_id == wedding.id).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found")

    data = payload.model_dump(exclude_unset=True)
    acc_fields = {"requires_accessibility", "wheelchair_users_count", "assistance_needed_count", "affected_guest_names", "additional_requirements"}

    for k, v in data.items():
        if k in acc_fields:
            continue
        setattr(guest, k, v)

    if any(f in data for f in acc_fields):
        acc = guest.accessibility
        if not acc:
            acc = AccessibilityRequirement(guest_id=guest.id)
            db.add(acc)
        for f in acc_fields:
            if f in data and data[f] is not None:
                setattr(acc, f, data[f])

    # If guest cancelled, release seats cleanly
    if data.get("attendance_status") == AttendanceStatus.CANCELLED.value:
        rec_res = (
            db.query(SeatReservation)
            .filter(SeatReservation.guest_id == guest.id, SeatReservation.event_section == EventSection.RECEPTION.value)
            .all()
        )
        affected_tables = {r.table for r in rec_res}
        for r in rec_res:
            db.delete(r)
        db.flush()
        for t in affected_tables:
            update_table_condition_occupancy(db, t)

    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=EventSection.RECEPTION.value,
            action="GUEST_UPDATED",
            actor=organiser.full_name,
            details=f"Updated {guest.full_name}: {', '.join(data.keys())}.",
        )
    )
    db.commit()
    db.refresh(guest)
    return serialize_guest(guest)


@router.patch("/{guest_id}/priority")
def toggle_priority(
    guest_id: int,
    payload: GuestPriorityRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    guest = db.query(Guest).filter(Guest.id == guest_id, Guest.wedding_id == wedding.id).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found")
    guest.is_priority = payload.is_priority
    guest.priority_reason = payload.priority_reason.strip()
    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=EventSection.RECEPTION.value,
            action="PRIORITY_UPDATED",
            actor=organiser.full_name,
            details=f"Set priority={payload.is_priority} for {guest.full_name}.",
        )
    )
    db.commit()
    db.refresh(guest)
    return serialize_guest(guest)


@router.delete("/{guest_id}")
def delete_guest(
    guest_id: int,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    guest = db.query(Guest).filter(Guest.id == guest_id, Guest.wedding_id == wedding.id).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found")
    affected_tables = {r.table for r in guest.reservations}
    name = guest.full_name
    db.delete(guest)
    db.flush()
    for t in affected_tables:
        update_table_condition_occupancy(db, t)
    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=EventSection.RECEPTION.value,
            action="GUEST_DELETED",
            actor=organiser.full_name,
            details=f"Removed guest record {name}.",
        )
    )
    db.commit()
    return {"status": "deleted"}
