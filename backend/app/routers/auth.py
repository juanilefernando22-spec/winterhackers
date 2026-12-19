from __future__ import annotations

import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import (
    create_access_token,
    generate_registration_id,
    generate_unique_wedding_code,
    get_current_guest,
    get_current_organiser,
    hash_password,
    verify_password,
)
from ..database import get_db
from ..models import (
    AccessibilityRequirement,
    EventSection,
    GiftPreference,
    Guest,
    Organiser,
    SeatingAuditLog,
    UserRole,
    WeddingEvent,
)
from ..qr_service import build_qr_payload, generate_qr_data_url
from ..schemas import (
    GuestLoginRequest,
    GuestRegisterRequest,
    OrganiserLoginRequest,
    OrganiserRegisterRequest,
)
from ..table_builder import build_section_tables

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _serialize_wedding_public(w: WeddingEvent) -> dict:
    return {
        "id": w.id,
        "organiser_code": w.organiser_code,
        "wedding_name": w.wedding_name,
        "couple_names": w.couple_names,
        "wedding_date": w.wedding_date,
        "wedding_time": w.wedding_time,
        "reception_date": w.reception_date,
        "reception_time": w.reception_time,
        "reception_venue": w.reception_venue,
        "reception_address": w.reception_address,
        "marriage_venue": w.marriage_venue,
        "marriage_address": w.marriage_address,
        "gift_intro_note": w.gift_intro_note,
    }


@router.get("/wedding-lookup/{organiser_code}")
def lookup_wedding_by_code(organiser_code: str, db: Session = Depends(get_db)):
    code = organiser_code.strip().upper()
    wedding = db.query(WeddingEvent).filter(WeddingEvent.organiser_code == code).first()
    if not wedding:
        raise HTTPException(status_code=404, detail="No wedding event found for that Organiser Code.")
    return _serialize_wedding_public(wedding)


@router.post("/organiser/register", status_code=status.HTTP_201_CREATED)
def register_organiser(payload: OrganiserRegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(Organiser).filter(Organiser.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail="An organiser account with this email already exists.")

    organiser = Organiser(
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip(),
        phone=payload.phone.strip(),
        password_hash=hash_password(payload.password),
        role=UserRole.ORGANISER.value,
    )
    db.add(organiser)
    db.flush()

    year = None
    if payload.wedding_date and len(payload.wedding_date) >= 4 and payload.wedding_date[:4].isdigit():
        year = int(payload.wedding_date[:4])
    organiser_code = generate_unique_wedding_code(db, year=year)

    wedding = WeddingEvent(
        organiser_id=organiser.id,
        organiser_code=organiser_code,
        wedding_name=payload.wedding_name.strip(),
        couple_names=payload.couple_names.strip(),
        wedding_date=payload.wedding_date,
        wedding_time=payload.wedding_time,
        reception_date=payload.reception_date,
        reception_time=payload.reception_time,
        reception_venue=payload.reception_venue.strip(),
        reception_address=payload.reception_address.strip(),
        reception_capacity=payload.reception_capacity,
        reception_tables_count=payload.reception_tables_count,
        reception_seats_per_table=payload.reception_seats_per_table,
        reception_wheelchair_spaces=payload.reception_wheelchair_spaces,
        reception_emergency_tables=payload.reception_emergency_tables,
        reception_emergency_seats_per_table=payload.reception_emergency_seats_per_table,
        marriage_venue=payload.marriage_venue.strip(),
        marriage_address=payload.marriage_address.strip(),
        marriage_capacity=payload.marriage_capacity,
        marriage_tables_count=payload.marriage_tables_count,
        marriage_seats_per_table=payload.marriage_seats_per_table,
        marriage_wheelchair_spaces=payload.marriage_wheelchair_spaces,
        marriage_emergency_tables=payload.marriage_emergency_tables,
        marriage_emergency_seats_per_table=payload.marriage_emergency_seats_per_table,
        gift_intro_note=payload.gift_intro_note,
    )
    db.add(wedding)
    db.flush()

    # Build Reception & Marriage tables separately
    build_section_tables(
        db, wedding.id, EventSection.RECEPTION.value,
        payload.reception_tables_count, payload.reception_seats_per_table,
        payload.reception_wheelchair_spaces, payload.reception_emergency_tables,
        payload.reception_emergency_seats_per_table,
    )
    build_section_tables(
        db, wedding.id, EventSection.MARRIAGE.value,
        payload.marriage_tables_count, payload.marriage_seats_per_table,
        payload.marriage_wheelchair_spaces, payload.marriage_emergency_tables,
        payload.marriage_emergency_seats_per_table,
    )

    for g in payload.gifts:
        if g.name.strip():
            db.add(
                GiftPreference(
                    wedding_id=wedding.id,
                    name=g.name.strip(),
                    category=g.category.strip() or "Home & Living",
                    description=g.description.strip(),
                    estimated_price=g.estimated_price.strip(),
                    external_link=g.external_link.strip(),
                    image_url=g.image_url.strip(),
                )
            )

    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=EventSection.RECEPTION.value,
            action="WEDDING_CREATED",
            actor=organiser.full_name,
            details=f"Created wedding '{wedding.wedding_name}' with unique code {organiser_code}.",
        )
    )
    db.commit()

    token = create_access_token(
        {
            "sub": str(organiser.id),
            "role": UserRole.ORGANISER.value,
            "wedding_id": wedding.id,
            "email": organiser.email,
        }
    )
    return {
        "access_token": token,
        "role": UserRole.ORGANISER.value,
        "organiser": {"id": organiser.id, "full_name": organiser.full_name, "email": organiser.email},
        "wedding": _serialize_wedding_public(wedding),
    }


@router.post("/organiser/login")
def login_organiser(payload: OrganiserLoginRequest, db: Session = Depends(get_db)):
    organiser = db.query(Organiser).filter(Organiser.email == payload.email.lower().strip()).first()
    if not organiser or not verify_password(payload.password, organiser.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    q = db.query(WeddingEvent).filter(WeddingEvent.organiser_id == organiser.id)
    if payload.organiser_code:
        q = q.filter(WeddingEvent.organiser_code == payload.organiser_code.strip().upper())
    wedding = q.first()
    if not wedding:
        raise HTTPException(status_code=404, detail="No matching wedding found for this organiser account.")

    token = create_access_token(
        {
            "sub": str(organiser.id),
            "role": UserRole.ORGANISER.value,
            "wedding_id": wedding.id,
            "email": organiser.email,
        }
    )
    return {
        "access_token": token,
        "role": UserRole.ORGANISER.value,
        "organiser": {"id": organiser.id, "full_name": organiser.full_name, "email": organiser.email},
        "wedding": _serialize_wedding_public(wedding),
    }


@router.get("/organiser/me")
def get_organiser_session(auth=Depends(get_current_organiser)):
    organiser, wedding = auth
    return {
        "role": UserRole.ORGANISER.value,
        "organiser": {"id": organiser.id, "full_name": organiser.full_name, "email": organiser.email, "phone": organiser.phone},
        "wedding": _serialize_wedding_public(wedding),
    }


@router.post("/guest/register", status_code=status.HTTP_201_CREATED)
def register_guest(payload: GuestRegisterRequest, db: Session = Depends(get_db)):
    code = payload.organiser_code.strip().upper()
    wedding = db.query(WeddingEvent).filter(WeddingEvent.organiser_code == code).first()
    if not wedding:
        raise HTTPException(status_code=404, detail="Invalid Wedding Organiser Code. Please verify your invitation.")

    inv_id = payload.invitation_id.strip().upper()
    mobile = "".join(ch for ch in payload.mobile_number if ch.isdigit() or ch == "+").strip()
    if len(mobile) < 6:
        raise HTTPException(status_code=400, detail="Please enter a valid mobile number.")

    # Duplicate prevention using invitation ID and mobile number within the same wedding
    dup_inv = (
        db.query(Guest)
        .filter(Guest.wedding_id == wedding.id, Guest.invitation_id == inv_id)
        .first()
    )
    if dup_inv:
        raise HTTPException(
            status_code=409,
            detail=f"Invitation ID '{inv_id}' is already registered. Please use Guest Login to view your QR pass.",
        )
    dup_mob = (
        db.query(Guest)
        .filter(Guest.wedding_id == wedding.id, Guest.mobile_number == mobile)
        .first()
    )
    if dup_mob:
        raise HTTPException(
            status_code=409,
            detail=f"Mobile number '{mobile}' is already registered for this wedding. Please use Guest Login.",
        )

    reg_id = generate_registration_id(wedding.organiser_code)
    qr_token = secrets.token_urlsafe(24)

    guest = Guest(
        wedding_id=wedding.id,
        registration_id=reg_id,
        invitation_id=inv_id,
        full_name=payload.full_name.strip(),
        mobile_number=mobile,
        email=(payload.email or "").strip(),
        attendees_count=payload.attendees_count,
        family_members_count=payload.family_members_count,
        family_group_name=payload.family_group_name.strip(),
        attending_reception=payload.attending_reception,
        attending_marriage=payload.attending_marriage,
        food_preference=payload.food_preference.strip() or "Vegetarian",
        seating_preference=payload.seating_preference.strip(),
        notes=payload.notes.strip(),
        qr_token=qr_token,
    )
    db.add(guest)
    db.flush()

    acc = AccessibilityRequirement(
        guest_id=guest.id,
        requires_accessibility=payload.requires_accessibility,
        wheelchair_users_count=payload.wheelchair_users_count if payload.requires_accessibility else 0,
        assistance_needed_count=payload.assistance_needed_count if payload.requires_accessibility else 0,
        affected_guest_names=payload.affected_guest_names.strip() if payload.requires_accessibility else "",
        additional_requirements=payload.additional_requirements.strip() if payload.requires_accessibility else "",
    )
    db.add(acc)
    db.add(
        SeatingAuditLog(
            wedding_id=wedding.id,
            event_section=EventSection.RECEPTION.value,
            action="GUEST_REGISTERED",
            actor=guest.full_name,
            details=(
                f"{guest.full_name} registered ({guest.attendees_count} attendees, "
                f"WC={acc.wheelchair_users_count}, Inv={guest.invitation_id})."
            ),
        )
    )
    db.commit()
    db.refresh(guest)

    qr_payload = build_qr_payload(guest.registration_id, wedding.organiser_code, guest.qr_token)
    qr_data_url = generate_qr_data_url(qr_payload)

    token = create_access_token(
        {
            "sub": str(guest.id),
            "role": UserRole.GUEST.value,
            "wedding_id": wedding.id,
            "reg_id": guest.registration_id,
        }
    )

    return {
        "access_token": token,
        "role": UserRole.GUEST.value,
        "guest": {
            "id": guest.id,
            "registration_id": guest.registration_id,
            "invitation_id": guest.invitation_id,
            "full_name": guest.full_name,
            "mobile_number": guest.mobile_number,
            "attendees_count": guest.attendees_count,
            "family_members_count": guest.family_members_count,
            "requires_accessibility": acc.requires_accessibility,
            "wheelchair_users_count": acc.wheelchair_users_count,
            "qr_payload": qr_payload,
            "qr_data_url": qr_data_url,
        },
        "wedding": _serialize_wedding_public(wedding),
        "message": "Your registration is confirmed! Present this QR code at the wedding entrance so our team can welcome you and direct you straight to your assigned table.",
    }


@router.post("/guest/login")
def login_guest(payload: GuestLoginRequest, db: Session = Depends(get_db)):
    code = payload.organiser_code.strip().upper()
    wedding = db.query(WeddingEvent).filter(WeddingEvent.organiser_code == code).first()
    if not wedding:
        raise HTTPException(status_code=404, detail="Wedding Organiser Code not found.")

    mobile = "".join(ch for ch in payload.mobile_number if ch.isdigit() or ch == "+").strip()
    q = db.query(Guest).filter(Guest.wedding_id == wedding.id, Guest.mobile_number == mobile)
    if payload.invitation_id:
        q = q.filter(Guest.invitation_id == payload.invitation_id.strip().upper())
    guest = q.first()
    if not guest:
        raise HTTPException(status_code=401, detail="No matching guest registration found for those details.")

    token = create_access_token(
        {
            "sub": str(guest.id),
            "role": UserRole.GUEST.value,
            "wedding_id": wedding.id,
            "reg_id": guest.registration_id,
        }
    )
    return {
        "access_token": token,
        "role": UserRole.GUEST.value,
        "guest_id": guest.id,
        "registration_id": guest.registration_id,
        "full_name": guest.full_name,
        "wedding": _serialize_wedding_public(wedding),
    }


@router.get("/guest/portal")
def get_guest_portal(guest: Guest = Depends(get_current_guest), db: Session = Depends(get_db)):
    """Strictly isolated guest view — never exposes any other guest's private details."""
    wedding = db.query(WeddingEvent).filter(WeddingEvent.id == guest.wedding_id).first()
    qr_payload = build_qr_payload(guest.registration_id, wedding.organiser_code, guest.qr_token)
    qr_data_url = generate_qr_data_url(qr_payload)

    def _assignments_for(section: str):
        grouped: dict[int, dict] = {}
        for r in guest.reservations:
            if r.event_section != section:
                continue
            tbl = r.table
            if tbl.id not in grouped:
                grouped[tbl.id] = {
                    "table_code": tbl.table_code,
                    "table_label": tbl.label,
                    "zone": tbl.zone,
                    "is_accessible": tbl.is_accessible,
                    "is_priority_zone": tbl.is_priority_zone,
                    "seats": [],
                }
            grouped[tbl.id]["seats"].append(
                {
                    "seat_number": r.seat.seat_number,
                    "seat_label": r.seat.seat_label,
                    "is_wheelchair_seat": r.is_wheelchair_seat,
                    "occupant_name": r.occupant_name,
                }
            )
        return list(grouped.values())

    gifts = (
        db.query(GiftPreference)
        .filter(GiftPreference.wedding_id == wedding.id)
        .order_by(GiftPreference.id.desc())
        .all()
    )

    from ..models import Announcement
    announcements = (
        db.query(Announcement)
        .filter(Announcement.wedding_id == wedding.id)
        .order_by(Announcement.created_at.desc())
        .limit(8)
        .all()
    )

    acc = guest.accessibility
    return {
        "guest": {
            "id": guest.id,
            "registration_id": guest.registration_id,
            "invitation_id": guest.invitation_id,
            "full_name": guest.full_name,
            "mobile_number": guest.mobile_number,
            "email": guest.email,
            "attendees_count": guest.attendees_count,
            "family_members_count": guest.family_members_count,
            "family_group_name": guest.family_group_name,
            "attending_reception": guest.attending_reception,
            "attending_marriage": guest.attending_marriage,
            "food_preference": guest.food_preference,
            "seating_preference": guest.seating_preference,
            "is_priority": guest.is_priority,
            "attendance_status": guest.attendance_status,
            "marriage_attendance_status": guest.marriage_attendance_status,
            "checked_in_at": guest.checked_in_at.isoformat() if guest.checked_in_at else None,
            "accessibility": {
                "requires_accessibility": acc.requires_accessibility if acc else False,
                "wheelchair_users_count": acc.wheelchair_users_count if acc else 0,
                "assistance_needed_count": acc.assistance_needed_count if acc else 0,
                "affected_guest_names": acc.affected_guest_names if acc else "",
                "additional_requirements": acc.additional_requirements if acc else "",
            },
        },
        "qr_payload": qr_payload,
        "qr_data_url": qr_data_url,
        "reception_seating": _assignments_for(EventSection.RECEPTION.value),
        "marriage_seating": _assignments_for(EventSection.MARRIAGE.value),
        "wedding": _serialize_wedding_public(wedding),
        "gifts": [
            {
                "id": gf.id,
                "name": gf.name,
                "category": gf.category,
                "description": gf.description,
                "estimated_price": gf.estimated_price,
                "external_link": gf.external_link,
                "image_url": gf.image_url,
            }
            for gf in gifts
        ],
        "announcements": [
            {
                "id": a.id,
                "event_section": a.event_section,
                "title": a.title,
                "message": a.message,
                "priority": a.priority,
                "created_at": a.created_at.isoformat(),
            }
            for a in announcements
        ],
    }
