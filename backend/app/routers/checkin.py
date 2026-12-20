from __future__ import annotations

import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth import get_current_organiser
from ..database import get_db
from ..models import AttendanceLog, AttendanceStatus, EventSection, Guest, SeatingAuditLog
from ..schemas import CheckInManualRequest, CheckInQRRequest

router = APIRouter(prefix="/api/checkin", tags=["QR Check-In & Manual Registration"])


def _guest_seating_summary(guest: Guest, section: str) -> list[dict]:
    grouped: dict[int, dict] = {}
    for r in guest.reservations:
        if r.event_section != section:
            continue
        t = r.table
        if t.id not in grouped:
            grouped[t.id] = {
                "table_code": t.table_code,
                "table_label": t.label,
                "zone": t.zone,
                "seats": [],
            }
        grouped[t.id]["seats"].append(
            {"seat_number": r.seat.seat_number, "is_wheelchair": r.is_wheelchair_seat}
        )
    return list(grouped.values())


@router.get("/search")
def search_guests_for_checkin(
    q: str = Query(..., min_length=1),
    event_section: str = Query(EventSection.RECEPTION.value),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    needle = q.strip().lower()
    guests = db.query(Guest).filter(Guest.wedding_id == wedding.id).all()
    matches = [
        g for g in guests
        if needle in g.full_name.lower()
        or needle in g.invitation_id.lower()
        or needle in g.registration_id.lower()
        or needle in g.mobile_number.lower()
    ]
    section = event_section.upper()
    return [
        {
            "id": g.id,
            "registration_id": g.registration_id,
            "invitation_id": g.invitation_id,
            "full_name": g.full_name,
            "mobile_number": g.mobile_number,
            "attendees_count": g.attendees_count,
            "is_priority": g.is_priority,
            "wheelchair_users_count": g.accessibility.wheelchair_users_count if g.accessibility and g.accessibility.requires_accessibility else 0,
            "attendance_status": g.attendance_status if section == EventSection.RECEPTION.value else g.marriage_attendance_status,
            "checked_in_at": (g.checked_in_at if section == EventSection.RECEPTION.value else g.marriage_checked_in_at).isoformat()
            if (g.checked_in_at if section == EventSection.RECEPTION.value else g.marriage_checked_in_at)
            else None,
            "seating": _guest_seating_summary(g, section),
        }
        for g in matches[:15]
    ]


@router.post("/qr")
def check_in_with_qr(
    payload: CheckInQRRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    raw = payload.qr_data.strip()
    section = payload.event_section.upper()

    reg_id = None
    qr_token = None
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            if parsed.get("wedding_code") and parsed["wedding_code"].upper() != wedding.organiser_code:
                raise HTTPException(status_code=403, detail="This QR pass belongs to a different wedding event.")
            reg_id = parsed.get("reg_id")
            qr_token = parsed.get("token")
    except json.JSONDecodeError:
        reg_id = raw

    guest = None
    if qr_token:
        guest = db.query(Guest).filter(Guest.wedding_id == wedding.id, Guest.qr_token == qr_token).first()
    if not guest and reg_id:
        guest = (
            db.query(Guest)
            .filter(
                Guest.wedding_id == wedding.id,
                (Guest.registration_id == reg_id.upper()) | (Guest.invitation_id == reg_id.upper()),
            )
            .first()
        )
    if not guest:
        raise HTTPException(status_code=404, detail="Invalid or unrecognised QR code for this wedding.")

    return _perform_checkin(db, wedding.id, guest, section, "QR_SCAN", payload.actual_arrived_count, payload.staff_name or organiser.full_name, "")


@router.post("/manual")
def check_in_manual(
    payload: CheckInManualRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    guest = db.query(Guest).filter(Guest.id == payload.guest_id, Guest.wedding_id == wedding.id).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found.")
    return _perform_checkin(
        db,
        wedding.id,
        guest,
        payload.event_section.upper(),
        "MANUAL_SEARCH",
        payload.actual_arrived_count,
        payload.staff_name or organiser.full_name,
        payload.notes,
    )


def _perform_checkin(
    db: Session,
    wedding_id: int,
    guest: Guest,
    section: str,
    method: str,
    arrived_count: int | None,
    staff_name: str,
    notes: str,
) -> dict:
    current_status = guest.attendance_status if section == EventSection.RECEPTION.value else guest.marriage_attendance_status
    seating = _guest_seating_summary(guest, section)

    # Prevent duplicate check-ins!
    if current_status in (AttendanceStatus.ARRIVED.value, AttendanceStatus.WALK_IN.value):
        checked_at = guest.checked_in_at if section == EventSection.RECEPTION.value else guest.marriage_checked_in_at
        return {
            "already_checked_in": True,
            "message": f"{guest.full_name} has already checked in at {checked_at.strftime('%I:%M %p') if checked_at else 'earlier'}. Duplicate check-in prevented.",
            "guest": {
                "id": guest.id,
                "registration_id": guest.registration_id,
                "invitation_id": guest.invitation_id,
                "full_name": guest.full_name,
                "attendees_count": guest.attendees_count,
                "actual_arrived_count": guest.actual_arrived_count or guest.attendees_count,
                "is_priority": guest.is_priority,
                "wheelchair_users_count": guest.accessibility.wheelchair_users_count if guest.accessibility and guest.accessibility.requires_accessibility else 0,
                "status": current_status,
            },
            "seating": seating,
        }

    now = datetime.now(timezone.utc)
    count = arrived_count if arrived_count and arrived_count > 0 else guest.attendees_count
    if section == EventSection.RECEPTION.value:
        guest.attendance_status = AttendanceStatus.ARRIVED.value
        guest.checked_in_at = now
        guest.actual_arrived_count = count
    else:
        guest.marriage_attendance_status = AttendanceStatus.ARRIVED.value
        guest.marriage_checked_in_at = now

    db.add(
        AttendanceLog(
            wedding_id=wedding_id,
            guest_id=guest.id,
            event_section=section,
            method=method,
            arrived_count=count,
            staff_name=staff_name,
            notes=notes,
        )
    )
    db.add(
        SeatingAuditLog(
            wedding_id=wedding_id,
            event_section=section,
            action="GUEST_CHECKED_IN",
            actor=staff_name,
            details=f"{guest.full_name} ({guest.registration_id}) checked in via {method} ({count} arrived).",
        )
    )
    db.commit()

    return {
        "already_checked_in": False,
        "message": f"Welcome, {guest.full_name}! Marked as ARRIVED.",
        "guest": {
            "id": guest.id,
            "registration_id": guest.registration_id,
            "invitation_id": guest.invitation_id,
            "full_name": guest.full_name,
            "attendees_count": guest.attendees_count,
            "actual_arrived_count": count,
            "is_priority": guest.is_priority,
            "wheelchair_users_count": guest.accessibility.wheelchair_users_count if guest.accessibility and guest.accessibility.requires_accessibility else 0,
            "status": AttendanceStatus.ARRIVED.value,
            "checked_in_at": now.isoformat(),
        },
        "seating": seating,
    }


@router.get("/recent")
def recent_checkins(
    event_section: str = Query(EventSection.RECEPTION.value),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    logs = (
        db.query(AttendanceLog)
        .filter(AttendanceLog.wedding_id == wedding.id, AttendanceLog.event_section == event_section.upper())
        .order_by(AttendanceLog.timestamp.desc())
        .limit(20)
        .all()
    )
    return [
        {
            "id": l.id,
            "guest_name": l.guest.full_name,
            "registration_id": l.guest.registration_id,
            "method": l.method,
            "arrived_count": l.arrived_count,
            "staff_name": l.staff_name,
            "timestamp": l.timestamp.isoformat(),
            "seating": _guest_seating_summary(l.guest, event_section.upper()),
        }
        for l in logs
    ]
