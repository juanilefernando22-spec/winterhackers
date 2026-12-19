from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth import get_current_organiser
from ..database import get_db
from ..models import (
    Announcement,
    AttendanceStatus,
    EmergencySuggestion,
    EventSection,
    Guest,
    Seat,
    SeatReservation,
    SeatingAuditLog,
    TableCondition,
    TableConditionReport,
    VenueTable,
)
from ..schemas import AnnouncementCreate, WeddingUpdateRequest
from ..seating_engine import UNAVAILABLE_CONDITIONS

router = APIRouter(prefix="/api/wedding", tags=["Wedding & Dashboard"])


@router.get("/details")
def get_wedding_details(auth=Depends(get_current_organiser)):
    organiser, w = auth
    return {
        "id": w.id,
        "organiser_name": organiser.full_name,
        "organiser_email": organiser.email,
        "organiser_code": w.organiser_code,
        "wedding_name": w.wedding_name,
        "couple_names": w.couple_names,
        "wedding_date": w.wedding_date,
        "wedding_time": w.wedding_time,
        "reception_date": w.reception_date,
        "reception_time": w.reception_time,
        "reception_venue": w.reception_venue,
        "reception_address": w.reception_address,
        "reception_capacity": w.reception_capacity,
        "reception_tables_count": w.reception_tables_count,
        "reception_seats_per_table": w.reception_seats_per_table,
        "reception_wheelchair_spaces": w.reception_wheelchair_spaces,
        "reception_emergency_tables": w.reception_emergency_tables,
        "marriage_venue": w.marriage_venue,
        "marriage_address": w.marriage_address,
        "marriage_capacity": w.marriage_capacity,
        "marriage_tables_count": w.marriage_tables_count,
        "marriage_seats_per_table": w.marriage_seats_per_table,
        "marriage_wheelchair_spaces": w.marriage_wheelchair_spaces,
        "marriage_emergency_tables": w.marriage_emergency_tables,
        "theme_note": w.theme_note,
        "gift_intro_note": w.gift_intro_note,
    }


@router.put("/details")
def update_wedding_details(
    payload: WeddingUpdateRequest,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    organiser, wedding = auth
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(wedding, k, v)
    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=EventSection.RECEPTION.value,
            action="WEDDING_UPDATED",
            actor=organiser.full_name,
            details=f"Updated wedding settings: {', '.join(data.keys())}",
        )
    )
    db.commit()
    db.refresh(wedding)
    return {"status": "updated", "wedding_id": wedding.id, "updated_fields": list(data.keys())}


@router.get("/dashboard")
def get_dashboard_stats(
    event_section: str = Query(EventSection.RECEPTION.value),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    section = event_section.upper()
    if section not in (EventSection.RECEPTION.value, EventSection.MARRIAGE.value):
        section = EventSection.RECEPTION.value

    guests_q = db.query(Guest).filter(Guest.wedding_id == wedding.id)
    if section == EventSection.RECEPTION.value:
        active_guests = [
            g for g in guests_q.all()
            if g.attending_reception and g.attendance_status != AttendanceStatus.CANCELLED.value
        ]
        arrived_guests = [g for g in active_guests if g.attendance_status in (AttendanceStatus.ARRIVED.value, AttendanceStatus.WALK_IN.value)]
        arrived_headcount = sum((g.actual_arrived_count or g.attendees_count) for g in arrived_guests)
    else:
        active_guests = [
            g for g in guests_q.all()
            if g.attending_marriage and g.marriage_attendance_status != AttendanceStatus.CANCELLED.value
        ]
        arrived_guests = [g for g in active_guests if g.marriage_attendance_status in (AttendanceStatus.ARRIVED.value, AttendanceStatus.WALK_IN.value)]
        arrived_headcount = sum(g.attendees_count for g in arrived_guests)

    total_registered_parties = len(active_guests)
    total_expected_attendees = sum(g.attendees_count for g in active_guests)
    not_arrived_parties = max(0, total_registered_parties - len(arrived_guests))
    not_arrived_headcount = max(0, total_expected_attendees - arrived_headcount)
    walk_in_guests = [g for g in active_guests if g.is_walk_in]
    walk_in_headcount = sum(g.attendees_count for g in walk_in_guests)

    wc_required = sum(
        (g.accessibility.wheelchair_users_count if g.accessibility and g.accessibility.requires_accessibility else 0)
        for g in active_guests
    )
    priority_parties = sum(1 for g in active_guests if g.is_priority)

    tables = (
        db.query(VenueTable)
        .filter(VenueTable.wedding_id == wedding.id, VenueTable.event_section == section)
        .all()
    )
    active_healthy_tables = [
        t for t in tables if t.is_active and t.condition not in UNAVAILABLE_CONDITIONS
    ]
    normal_healthy_tables = [t for t in active_healthy_tables if not t.is_emergency]
    active_emergency_tables = [t for t in active_healthy_tables if t.is_emergency]
    inactive_emergency_tables = [
        t for t in tables if t.is_emergency and not t.is_active and t.condition not in UNAVAILABLE_CONDITIONS
    ]
    damaged_tables = [t for t in tables if t.condition in UNAVAILABLE_CONDITIONS]

    normal_capacity = sum(t.capacity for t in normal_healthy_tables)
    active_total_capacity = sum(t.capacity for t in active_healthy_tables)
    emergency_reserve_seats = sum(t.capacity for t in inactive_emergency_tables)
    emergency_active_seats = sum(t.capacity for t in active_emergency_tables)

    reserved_wc_seats = sum(
        s.is_reserved_wheelchair for t in active_healthy_tables for s in t.seats
    )
    occupied_seats = (
        db.query(SeatReservation)
        .filter(SeatReservation.wedding_id == wedding.id, SeatReservation.event_section == section)
        .count()
    )
    occupied_wc_seats = (
        db.query(SeatReservation)
        .filter(
            SeatReservation.wedding_id == wedding.id,
            SeatReservation.event_section == section,
            SeatReservation.is_wheelchair_seat.is_(True),
        )
        .count()
    )

    available_seats = max(0, active_total_capacity - occupied_seats)
    available_regular_seats = max(0, (active_total_capacity - reserved_wc_seats) - (occupied_seats - occupied_wc_seats))
    available_wc_seats = max(0, reserved_wc_seats - occupied_wc_seats)
    overflow_guests = max(0, total_expected_attendees - active_total_capacity)
    additional_guests = max(0, max(total_expected_attendees, arrived_headcount) - normal_capacity)

    open_damage_reports = (
        db.query(TableConditionReport)
        .filter(
            TableConditionReport.wedding_id == wedding.id,
            TableConditionReport.event_section == section,
            TableConditionReport.status == "OPEN",
        )
        .order_by(TableConditionReport.created_at.desc())
        .all()
    )

    pending_emergency = (
        db.query(EmergencySuggestion)
        .filter(
            EmergencySuggestion.wedding_id == wedding.id,
            EmergencySuggestion.event_section == section,
            EmergencySuggestion.status == "PENDING",
        )
        .order_by(EmergencySuggestion.created_at.desc())
        .all()
    )

    # Zone utilization for charts
    zone_map: dict[str, dict[str, int]] = {}
    for t in active_healthy_tables:
        occ = db.query(SeatReservation).filter(SeatReservation.table_id == t.id).count()
        entry = zone_map.setdefault(t.zone, {"zone": t.zone, "capacity": 0, "occupied": 0, "available": 0})
        entry["capacity"] += t.capacity
        entry["occupied"] += occ
        entry["available"] += max(0, t.capacity - occ)

    # Food preference breakdown
    food_counts: dict[str, int] = {}
    for g in active_guests:
        pref = g.food_preference or "No Preference"
        food_counts[pref] = food_counts.get(pref, 0) + g.attendees_count

    return {
        "event_section": section,
        "stats": {
            "total_registered_guests": total_registered_parties,
            "total_expected_attendees": total_expected_attendees,
            "guests_arrived_parties": len(arrived_guests),
            "guests_arrived_headcount": arrived_headcount,
            "guests_not_arrived_parties": not_arrived_parties,
            "guests_not_arrived_headcount": not_arrived_headcount,
            "total_capacity": active_total_capacity,
            "normal_capacity": normal_capacity,
            "available_seats": available_seats,
            "available_regular_seats": available_regular_seats,
            "occupied_seats": occupied_seats,
            "wheelchair_spaces_required": wc_required,
            "wheelchair_spaces_reserved": reserved_wc_seats,
            "wheelchair_spaces_available": available_wc_seats,
            "priority_guests": priority_parties,
            "emergency_seats_available": emergency_reserve_seats,
            "emergency_seats_active": emergency_active_seats,
            "additional_guests": additional_guests,
            "overflow_guests": overflow_guests,
            "walk_in_headcount": walk_in_headcount,
            "damaged_tables_count": len(damaged_tables),
            "unseated_headcount": max(0, total_expected_attendees - occupied_seats),
        },
        "alerts": {
            "damage_alerts": [
                {
                    "id": r.id,
                    "table_id": r.table_id,
                    "table_code": r.table.table_code,
                    "table_label": r.table.label,
                    "condition": r.new_condition,
                    "reason": r.reason,
                    "affected_guests_count": r.affected_guests_count,
                    "created_at": r.created_at.isoformat(),
                }
                for r in open_damage_reports
            ],
            "emergency_suggestions": [
                {
                    "id": s.id,
                    "table_id": s.table_id,
                    "overflow_count": s.overflow_count,
                    "seats_needed": s.seats_needed,
                    "message": s.message,
                    "status": s.status,
                    "created_at": s.created_at.isoformat(),
                }
                for s in pending_emergency
            ],
        },
        "charts": {
            "zone_utilization": list(zone_map.values()),
            "food_preferences": [{"name": k, "value": v} for k, v in food_counts.items()],
            "attendance_breakdown": [
                {"name": "Arrived", "value": arrived_headcount},
                {"name": "Expected", "value": not_arrived_headcount},
            ],
            "seat_allocation": [
                {"name": "Occupied", "value": occupied_seats - occupied_wc_seats},
                {"name": "WC Assigned", "value": occupied_wc_seats},
                {"name": "WC Reserved Free", "value": available_wc_seats},
                {"name": "Available", "value": available_regular_seats},
            ],
        },
    }


@router.get("/announcements")
def list_announcements(
    event_section: str = Query(None),
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    q = db.query(Announcement).filter(Announcement.wedding_id == wedding.id)
    if event_section:
        q = q.filter(Announcement.event_section == event_section.upper())
    items = q.order_by(Announcement.created_at.desc()).all()
    return [
        {
            "id": a.id,
            "event_section": a.event_section,
            "title": a.title,
            "message": a.message,
            "priority": a.priority,
            "created_at": a.created_at.isoformat(),
        }
        for a in items
    ]


@router.post("/announcements")
def create_announcement(
    payload: AnnouncementCreate,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    ann = Announcement(
        wedding_id=wedding.id,
        event_section=payload.event_section.upper(),
        title=payload.title.strip(),
        message=payload.message.strip(),
        priority=payload.priority.upper(),
    )
    db.add(ann)
    db.commit()
    db.refresh(ann)
    return {
        "id": ann.id,
        "event_section": ann.event_section,
        "title": ann.title,
        "message": ann.message,
        "priority": ann.priority,
        "created_at": ann.created_at.isoformat(),
    }


@router.delete("/announcements/{announcement_id}")
def delete_announcement(
    announcement_id: int,
    auth=Depends(get_current_organiser),
    db: Session = Depends(get_db),
):
    _org, wedding = auth
    ann = (
        db.query(Announcement)
        .filter(Announcement.id == announcement_id, Announcement.wedding_id == wedding.id)
        .first()
    )
    if not ann:
        raise HTTPException(status_code=404, detail="Announcement not found")
    db.delete(ann)
    db.commit()
    return {"status": "deleted"}
