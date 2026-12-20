"""WedWise AI — FastAPI Backend Server (AWS App Runner / RDS PostgreSQL / Cognito / S3 / Bedrock / CloudWatch)."""
import csv
import io
import json
import secrets
import time
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import check_db_health, get_db
from .deps import (
    AuthPrincipal,
    ensure_member_of_wedding,
    ensure_organiser_owns_wedding,
    get_current_principal,
    require_organiser,
)
from .logging_config import configure_logging
from .models import (
    AccessibilityRequirement,
    Announcement,
    AttendanceRecord,
    EmergencyRequest,
    EventTable,
    GiftPreference,
    GuestAccount,
    GuestGroup,
    GuestRegistration,
    Organiser,
    QrRegistrationRecord,
    SeatingAssignment,
    SeatingChangeHistory,
    TableConditionReport,
    WeddingEvent,
)
from .schemas import (
    AllocateIn,
    AnnouncementIn,
    BedrockAdviceIn,
    CheckInManualIn,
    CheckInScanIn,
    EmergencyActionIn,
    EventType,
    GiftIn,
    GiftUploadPresignIn,
    GuestRegisterIn,
    GuestUpdateIn,
    LoginIn,
    ManualMoveIn,
    MoveAssignmentIn,
    OrganiserRegisterIn,
    TableCreateIn,
    TableStatusIn,
    WalkInIn,
    WeddingCreateIn,
    WeddingUpdateIn,
    normalize_phone,
)
from .services.auth_service import (
    AuthError,
    ServiceNotConfiguredError,
    cognito_global_sign_out,
    cognito_login,
    cognito_register_user,
    cognito_update_wedding_attr,
    ensure_auth_mode,
    hash_dev_password,
    mint_dev_jwt,
    verify_dev_password,
)
from .services.bedrock_service import get_bedrock_advice
from .services.qr_service import render_qr_svg
from .services.s3_service import (
    build_qr_key,
    create_presigned_download,
    create_presigned_upload,
    put_private_object,
)
from .services.seating_engine import (
    USABLE_STATUSES,
    anonymized_bedrock_context,
    build_damage_plan,
    compute_stats,
    create_seats_for_table,
    create_tables_for_wedding,
    guest_assignment_summary,
    log_history,
    run_allocation,
    serialize_damage_report,
    serialize_seating_map,
    sync_table_statuses,
    validate_and_move_guest,
)

ALPHANUM = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
GIFT_CATEGORIES = [
    "Home Appliances",
    "Kitchen Equipment",
    "Furniture",
    "Gift Vouchers",
    "Home Decoration Items",
    "Custom Gifts",
]

settings = get_settings()
logger = configure_logging(settings.cloudwatch_log_group, settings.cloudwatch_log_stream, settings.aws_region)

app = FastAPI(
    title="WedWise AI API",
    version="2.0.0-aws",
    description="AWS-powered FastAPI backend for WedWise AI – Smart Wedding Seating Planner.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_and_logging_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 1)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path != "/health":
        logger.info(
            "http_request",
            extra={
                "structured": {
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": duration_ms,
                }
            },
        )
    return response


@app.exception_handler(ServiceNotConfiguredError)
async def _svc_unconfigured_handler(_request: Request, exc: ServiceNotConfiguredError):
    return JSONResponse(status_code=503, content={"detail": str(exc), "error": str(exc), "code": exc.code})


@app.exception_handler(Exception)
async def _unhandled_exception_handler(request: Request, exc: Exception):
    logger.error(
        "unhandled_error",
        extra={"structured": {"path": request.url.path, "error_type": type(exc).__name__}},
    )
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


# ---------- Helpers ----------
def _generate_wedding_code(db: Session, year: int = 2026) -> str:
    for _ in range(100):
        code = f"WED-{year}-{''.join(secrets.choice(ALPHANUM) for _ in range(5))}"
        if not db.scalar(select(WeddingEvent.id).where(WeddingEvent.wedding_code == code)):
            return code
    return f"WED-{year}-{secrets.token_hex(3).upper()}"


def _generate_reg_id(db: Session) -> str:
    for _ in range(100):
        rid = f"WWG-2026-{secrets.randbelow(89999) + 10000}"
        if not db.scalar(select(GuestRegistration.id).where(GuestRegistration.registration_id == rid)):
            return rid
    return f"WWG-{secrets.token_hex(4).upper()}"


def _wedding_dict(w: WeddingEvent, public_only: bool = False) -> dict:
    base = {
        "id": w.id,
        "wedding_code": w.wedding_code,
        "wedding_name": w.wedding_name,
        "couple_names": w.couple_names,
        "wedding_date": w.wedding_date,
        "marriage_time": w.marriage_time,
        "marriage_venue": w.marriage_venue,
        "reception_date": w.reception_date,
        "reception_time": w.reception_time,
        "reception_venue": w.reception_venue,
        "gift_notes": w.gift_notes,
    }
    if not public_only:
        base.update(
            {
                "total_capacity": w.total_capacity,
                "normal_tables_count": w.normal_tables_count,
                "seats_per_table": w.seats_per_table,
                "wheelchair_spaces": w.wheelchair_spaces,
                "emergency_tables_count": w.emergency_tables_count,
                "created_at": w.created_at.isoformat(),
            }
        )
    return base


def _guest_dict(db: Session, g: GuestRegistration, include_assignments: bool = True) -> dict:
    acc = db.scalar(select(AccessibilityRequirement).where(AccessibilityRequirement.guest_id == g.id))
    grp = db.get(GuestGroup, g.group_id) if g.group_id else None
    att_r = db.scalar(select(AttendanceRecord).where(AttendanceRecord.guest_id == g.id, AttendanceRecord.event_type == "reception"))
    att_m = db.scalar(select(AttendanceRecord).where(AttendanceRecord.guest_id == g.id, AttendanceRecord.event_type == "marriage"))
    data = {
        "id": g.id,
        "wedding_id": g.wedding_id,
        "registration_id": g.registration_id,
        "invitation_id": g.invitation_id,
        "full_name": g.full_name,
        "phone": g.phone,
        "attending_count": g.attending_count,
        "family_count": g.family_count,
        "group_name": grp.name if grp else "",
        "family_seating_pref": g.family_seating_pref,
        "food_preference": g.food_preference,
        "priority_seating": g.priority_seating,
        "is_walk_in": g.is_walk_in,
        "cancelled": g.cancelled,
        "has_wheelchair": bool(acc and acc.has_wheelchair),
        "wheelchair_count": acc.wheelchair_count if acc else 0,
        "assistance_count": acc.assistance_count if acc else 0,
        "accessible_guest_names": acc.accessible_guest_names if acc else "",
        "accessibility_notes": acc.accessibility_notes if acc else "",
        "reception_status": "Cancelled" if g.cancelled else (att_r.status if att_r else "Registered"),
        "reception_checked_in_at": att_r.checked_in_at.isoformat() if (att_r and att_r.checked_in_at) else None,
        "marriage_status": "Cancelled" if g.cancelled else (att_m.status if att_m else "Registered"),
        "marriage_checked_in_at": att_m.checked_in_at.isoformat() if (att_m and att_m.checked_in_at) else None,
        "created_at": g.created_at.isoformat(),
    }
    if include_assignments:
        data["reception_assignment"] = guest_assignment_summary(db, g.id, "reception")
        data["marriage_assignment"] = guest_assignment_summary(db, g.id, "marriage")
    return data


def _gift_dict(g: GiftPreference) -> dict:
    return {
        "id": g.id,
        "wedding_id": g.wedding_id,
        "title": g.title,
        "category": g.category,
        "description": g.description,
        "optional_link": g.optional_link,
        "s3_image_key": g.s3_image_key,
        "image_url": create_presigned_download(g.s3_image_key) if g.s3_image_key else None,
        "created_at": g.created_at.isoformat(),
    }


def _create_wedding_record(db: Session, org: Organiser, body: WeddingCreateIn) -> WeddingEvent:
    code = _generate_wedding_code(db)
    total_cap = body.normal_tables_count * body.seats_per_table
    w = WeddingEvent(
        organiser_id=org.id,
        wedding_code=code,
        wedding_name=body.wedding_name.strip(),
        couple_names=body.couple_names.strip(),
        wedding_date=body.wedding_date.strip(),
        marriage_time=body.marriage_time.strip(),
        marriage_venue=body.marriage_venue.strip(),
        reception_date=(body.reception_date or body.wedding_date).strip(),
        reception_time=body.reception_time.strip(),
        reception_venue=(body.reception_venue or body.marriage_venue).strip(),
        total_capacity=total_cap,
        normal_tables_count=body.normal_tables_count,
        seats_per_table=body.seats_per_table,
        wheelchair_spaces=body.wheelchair_spaces,
        emergency_tables_count=body.emergency_tables_count,
        gift_notes=body.gift_notes.strip(),
    )
    db.add(w)
    db.flush()
    create_tables_for_wedding(db, w.id, "reception", body.normal_tables_count, body.seats_per_table, body.wheelchair_spaces, body.emergency_tables_count)
    create_tables_for_wedding(db, w.id, "marriage", body.normal_tables_count, body.seats_per_table, body.wheelchair_spaces, body.emergency_tables_count)
    log_history(db, w.id, "organiser", "WEDDING_CREATED", f"Created wedding {w.wedding_name} ({w.wedding_code})", "both")
    db.commit()
    db.refresh(w)
    return w


def _register_guest_flow(db: Session, body: GuestRegisterIn, issue_token: bool = True) -> dict:
    wcode = body.wedding_code.strip().upper()
    wedding = db.scalar(select(WeddingEvent).where(WeddingEvent.wedding_code == wcode))
    if not wedding:
        raise HTTPException(status_code=404, detail="Invalid Wedding Code. Please verify with your organiser.")

    inv = body.invitation_id.strip().upper()
    phone = normalize_phone(body.phone)
    if db.scalar(select(GuestRegistration.id).where(GuestRegistration.wedding_id == wedding.id, GuestRegistration.invitation_id == inv)):
        raise HTTPException(status_code=409, detail="This Invitation ID is already registered for this wedding.")
    if db.scalar(select(GuestAccount.id).where(GuestAccount.wedding_id == wedding.id, GuestAccount.phone == phone)):
        raise HTTPException(status_code=409, detail="This mobile number is already registered for this wedding.")

    mode = ensure_auth_mode()
    reg_id = _generate_reg_id(db)
    synth_email = f"guest-{wedding.id}-{reg_id.lower()}@guests.wedwise.invalid"
    if mode == "cognito":
        try:
            sub = cognito_register_user(synth_email, body.password, body.full_name, "guest", wedding.id)
        except AuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        dev_hash = None
    else:
        sub = f"dev-guest-{secrets.token_hex(8)}"
        dev_hash = hash_dev_password(body.password)

    group_id = None
    grp_name = body.group_name.strip()
    if grp_name:
        grp = db.scalar(select(GuestGroup).where(GuestGroup.wedding_id == wedding.id, GuestGroup.name == grp_name))
        if not grp:
            grp = GuestGroup(wedding_id=wedding.id, name=grp_name, seating_preference=body.family_seating_pref.strip())
            db.add(grp)
            db.flush()
        group_id = grp.id

    acc = GuestAccount(
        wedding_id=wedding.id,
        cognito_sub=sub,
        auth_email=synth_email,
        phone=phone,
        dev_password_hash=dev_hash,
    )
    db.add(acc)
    db.flush()

    reg = GuestRegistration(
        wedding_id=wedding.id,
        guest_account_id=acc.id,
        group_id=group_id,
        registration_id=reg_id,
        invitation_id=inv,
        full_name=body.full_name.strip(),
        phone=phone,
        attending_count=body.attending_count,
        family_count=min(body.family_count, max(0, body.attending_count - 1)),
        family_seating_pref=body.family_seating_pref.strip(),
        food_preference=body.food_preference.strip(),
        priority_seating=body.priority_seating,
    )
    db.add(reg)
    db.flush()

    wc_count = min(body.attending_count, body.wheelchair_count if body.wheelchair_count > 0 else 1) if body.has_wheelchair else 0
    db.add(
        AccessibilityRequirement(
            guest_id=reg.id,
            has_wheelchair=body.has_wheelchair,
            wheelchair_count=wc_count,
            assistance_count=body.assistance_count if body.has_wheelchair else 0,
            accessible_guest_names=body.accessible_guest_names.strip() if body.has_wheelchair else "",
            accessibility_notes=body.accessibility_notes.strip() if body.has_wheelchair else "",
        )
    )
    db.add(AttendanceRecord(wedding_id=wedding.id, guest_id=reg.id, event_type="reception", status="Registered"))
    db.add(AttendanceRecord(wedding_id=wedding.id, guest_id=reg.id, event_type="marriage", status="Registered"))

    qr_tok = f"WWQR-{secrets.token_hex(8).upper()}"
    s3_key = None
    if settings.s3_configured:
        try:
            svg = render_qr_svg(f"WW|{reg_id}|{qr_tok}", size_px=300)
            s3_key = put_private_object(build_qr_key(wedding.id, reg_id), svg.encode("utf-8"), "image/svg+xml")
        except Exception as exc:
            logger.warning("qr_s3_upload_failed", extra={"structured": {"error_type": type(exc).__name__}})
    db.add(QrRegistrationRecord(wedding_id=wedding.id, guest_id=reg.id, qr_token=qr_tok, s3_key=s3_key))
    log_history(db, wedding.id, "guest", "GUEST_REGISTERED", f"{reg.full_name} ({reg.attending_count} attending, WC={wc_count})", "both")
    db.commit()
    db.refresh(reg)

    resp: dict = {
        "role": "guest",
        "guest": _guest_dict(db, reg),
        "wedding": _wedding_dict(wedding, public_only=True),
        "auth_provider": mode,
    }
    if issue_token:
        if mode == "cognito":
            resp["tokens"] = cognito_login(synth_email, body.password)
        else:
            resp["tokens"] = {"id_token": mint_dev_jwt(sub, "guest", synth_email, wedding.id), "auth_provider": "dev_local"}
    return resp


# ---------- Health & Public ----------
@app.get("/health")
def health():
    db_ok = check_db_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "app": "WedWise AI FastAPI",
        "database_connected": db_ok,
        "services": settings.service_status(),
        "gift_categories": GIFT_CATEGORIES,
    }


@app.get("/api/weddings/validate-code")
def validate_code(code: str = Query(..., min_length=3, max_length=32), db: Session = Depends(get_db)):
    w = db.scalar(select(WeddingEvent).where(WeddingEvent.wedding_code == code.strip().upper()))
    if not w:
        raise HTTPException(status_code=404, detail="Invalid Wedding Code. Please check with your organiser.")
    return {"valid": True, "wedding": _wedding_dict(w, public_only=True)}


# ---------- Authentication ----------
@app.post("/auth/organiser/register", status_code=status.HTTP_201_CREATED)
def auth_organiser_register(body: OrganiserRegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(Organiser.id).where(Organiser.email == body.email)):
        raise HTTPException(status_code=409, detail="An organiser account with this email already exists.")
    mode = ensure_auth_mode()
    if mode == "cognito":
        try:
            sub = cognito_register_user(body.email, body.password, body.full_name, "organiser")
        except AuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        dev_hash = None
    else:
        sub = f"dev-org-{secrets.token_hex(8)}"
        dev_hash = hash_dev_password(body.password)

    org = Organiser(
        cognito_sub=sub,
        full_name=body.full_name.strip(),
        email=body.email,
        phone=normalize_phone(body.phone),
        dev_password_hash=dev_hash,
    )
    db.add(org)
    db.flush()

    wedding = None
    if body.wedding_name and body.couple_names and body.wedding_date and body.marriage_venue:
        wedding = _create_wedding_record(
            db,
            org,
            WeddingCreateIn(
                wedding_name=body.wedding_name,
                couple_names=body.couple_names,
                wedding_date=body.wedding_date,
                marriage_time=body.marriage_time,
                marriage_venue=body.marriage_venue,
                reception_date=body.reception_date,
                reception_time=body.reception_time,
                reception_venue=body.reception_venue,
                normal_tables_count=body.normal_tables_count,
                seats_per_table=body.seats_per_table,
                wheelchair_spaces=body.wheelchair_spaces,
                emergency_tables_count=body.emergency_tables_count,
                gift_notes=body.gift_notes,
            ),
        )
        if mode == "cognito":
            cognito_update_wedding_attr(body.email, wedding.id)
    else:
        db.commit()
        db.refresh(org)

    tokens = (
        cognito_login(body.email, body.password)
        if mode == "cognito"
        else {"id_token": mint_dev_jwt(sub, "organiser", body.email, wedding.id if wedding else None), "auth_provider": "dev_local"}
    )
    return {
        "role": "organiser",
        "auth_provider": mode,
        "user": {"id": org.id, "full_name": org.full_name, "email": org.email, "phone": org.phone},
        "wedding": _wedding_dict(wedding) if wedding else None,
        "tokens": tokens,
    }


@app.post("/auth/guest/register", status_code=status.HTTP_201_CREATED)
def auth_guest_register(body: GuestRegisterIn, db: Session = Depends(get_db)):
    return _register_guest_flow(db, body, issue_token=True)


@app.post("/auth/login")
def auth_login(body: LoginIn, db: Session = Depends(get_db)):
    mode = ensure_auth_mode()
    if body.role == "organiser":
        email = (body.email or body.identifier or "").strip().lower()
        if not email:
            raise HTTPException(status_code=400, detail="Email is required.")
        org = db.scalar(select(Organiser).where(Organiser.email == email))
        if not org:
            raise HTTPException(status_code=401, detail="Invalid organiser email or password.")
        if mode == "cognito":
            try:
                tokens = cognito_login(email, body.password)
            except AuthError as exc:
                raise HTTPException(status_code=401, detail=str(exc)) from exc
        else:
            if not verify_dev_password(body.password, org.dev_password_hash):
                raise HTTPException(status_code=401, detail="Invalid organiser email or password.")
            first_w = db.scalar(select(WeddingEvent).where(WeddingEvent.organiser_id == org.id).order_by(WeddingEvent.id.desc()))
            tokens = {"id_token": mint_dev_jwt(org.cognito_sub, "organiser", org.email, first_w.id if first_w else None), "auth_provider": "dev_local"}

        weddings = db.scalars(select(WeddingEvent).where(WeddingEvent.organiser_id == org.id).order_by(WeddingEvent.id.desc())).all()
        active = weddings[0] if weddings else None
        if body.wedding_code:
            match = next((w for w in weddings if w.wedding_code == body.wedding_code.strip().upper()), None)
            if not match:
                raise HTTPException(status_code=404, detail="Wedding code does not match this organiser account.")
            active = match
        return {
            "role": "organiser",
            "auth_provider": mode,
            "user": {"id": org.id, "full_name": org.full_name, "email": org.email, "phone": org.phone},
            "wedding": _wedding_dict(active) if active else None,
            "weddings": [_wedding_dict(w) for w in weddings],
            "tokens": tokens,
        }

    # Guest login
    wcode = (body.wedding_code or "").strip().upper()
    ident = (body.identifier or body.email or "").strip()
    if not wcode or not ident:
        raise HTTPException(status_code=400, detail="Wedding code and Invitation ID / mobile number are required.")
    wedding = db.scalar(select(WeddingEvent).where(WeddingEvent.wedding_code == wcode))
    if not wedding:
        raise HTTPException(status_code=401, detail="Invalid wedding code or login details.")
    norm_ph = normalize_phone(ident)
    reg = db.scalar(
        select(GuestRegistration).where(
            GuestRegistration.wedding_id == wedding.id,
            (GuestRegistration.phone == norm_ph)
            | (GuestRegistration.invitation_id == ident.upper())
            | (GuestRegistration.registration_id == ident.upper()),
        )
    )
    if not reg:
        raise HTTPException(status_code=401, detail="Invalid wedding code or login details.")
    acc = db.get(GuestAccount, reg.guest_account_id)
    if not acc:
        raise HTTPException(status_code=401, detail="Invalid login details.")
    if mode == "cognito":
        try:
            tokens = cognito_login(acc.auth_email, body.password)
        except AuthError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc
    else:
        if not verify_dev_password(body.password, acc.dev_password_hash):
            raise HTTPException(status_code=401, detail="Invalid wedding code or login details.")
        tokens = {"id_token": mint_dev_jwt(acc.cognito_sub, "guest", acc.auth_email, wedding.id), "auth_provider": "dev_local"}

    return {
        "role": "guest",
        "auth_provider": mode,
        "user": _guest_dict(db, reg),
        "wedding": _wedding_dict(wedding, public_only=True),
        "tokens": tokens,
    }


@app.post("/auth/logout")
def auth_logout(request: Request):
    access_tok = request.headers.get("X-Cognito-Access-Token", "")
    if access_tok and settings.cognito_configured:
        cognito_global_sign_out(access_tok)
    return {"ok": True}


@app.get("/auth/me")
def auth_me(p: AuthPrincipal = Depends(get_current_principal), db: Session = Depends(get_db)):
    if p.role == "organiser" and p.organiser:
        weddings = db.scalars(select(WeddingEvent).where(WeddingEvent.organiser_id == p.organiser.id).order_by(WeddingEvent.id.desc())).all()
        return {
            "authenticated": True,
            "role": "organiser",
            "auth_provider": p.provider,
            "user": {"id": p.organiser.id, "full_name": p.organiser.full_name, "email": p.organiser.email, "phone": p.organiser.phone},
            "wedding": _wedding_dict(weddings[0]) if weddings else None,
            "weddings": [_wedding_dict(w) for w in weddings],
        }
    if p.role == "guest" and p.guest_registration:
        wedding = db.get(WeddingEvent, p.guest_registration.wedding_id)
        return {
            "authenticated": True,
            "role": "guest",
            "auth_provider": p.provider,
            "user": _guest_dict(db, p.guest_registration),
            "wedding": _wedding_dict(wedding, public_only=True) if wedding else None,
        }
    raise HTTPException(status_code=401, detail="Not authenticated.")


# ---------- Wedding Management ----------
@app.post("/api/weddings", status_code=status.HTTP_201_CREATED)
def create_wedding(body: WeddingCreateIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    w = _create_wedding_record(db, p.organiser, body)
    return {"wedding": _wedding_dict(w)}


@app.get("/api/weddings")
def list_weddings(p: AuthPrincipal = Depends(get_current_principal), db: Session = Depends(get_db)):
    if p.role == "organiser" and p.organiser:
        ws = db.scalars(select(WeddingEvent).where(WeddingEvent.organiser_id == p.organiser.id).order_by(WeddingEvent.id.desc())).all()
        return {"weddings": [_wedding_dict(w) for w in ws]}
    if p.role == "guest" and p.guest_registration:
        w = db.get(WeddingEvent, p.guest_registration.wedding_id)
        return {"weddings": [_wedding_dict(w, public_only=True)] if w else []}
    return {"weddings": []}


@app.get("/api/weddings/{wedding_id}")
def get_wedding(
    wedding_id: int,
    event_type: EventType = Query("reception"),
    p: AuthPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    w = ensure_member_of_wedding(db, p, wedding_id)
    if p.role == "guest":
        anns = db.scalars(select(Announcement).where(Announcement.wedding_id == wedding_id).order_by(Announcement.id.desc()).limit(6)).all()
        return {
            "wedding": _wedding_dict(w, public_only=True),
            "announcements": [{"id": a.id, "event_type": a.event_type, "title": a.title, "body": a.body, "created_at": a.created_at.isoformat()} for a in anns],
        }
    stats_r = compute_stats(db, wedding_id, "reception")
    stats_m = compute_stats(db, wedding_id, "marriage")
    hist = db.scalars(select(SeatingChangeHistory).where(SeatingChangeHistory.wedding_id == wedding_id).order_by(SeatingChangeHistory.id.desc()).limit(15)).all()
    anns = db.scalars(select(Announcement).where(Announcement.wedding_id == wedding_id).order_by(Announcement.id.desc()).limit(10)).all()
    return {
        "wedding": _wedding_dict(w),
        "stats": stats_r if event_type == "reception" else stats_m,
        "reception_stats": stats_r,
        "marriage_stats": stats_m,
        "audit": [{"event_type": h.event_type, "actor_role": h.actor_role, "action": h.action, "details": h.details, "created_at": h.created_at.isoformat()} for h in hist],
        "announcements": [{"id": a.id, "event_type": a.event_type, "title": a.title, "body": a.body, "created_at": a.created_at.isoformat()} for a in anns],
    }


@app.put("/api/weddings/{wedding_id}")
def update_wedding(wedding_id: int, body: WeddingUpdateIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    w = ensure_organiser_owns_wedding(db, p, wedding_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(w, k, v.strip())
    log_history(db, wedding_id, "organiser", "WEDDING_UPDATED", "Updated wedding & venue details", "both")
    db.commit()
    db.refresh(w)
    return {"wedding": _wedding_dict(w)}


# ---------- Guest Management ----------
@app.post("/api/guests/register", status_code=status.HTTP_201_CREATED)
def api_guest_register(body: GuestRegisterIn, db: Session = Depends(get_db)):
    return _register_guest_flow(db, body, issue_token=True)


@app.get("/api/weddings/{wedding_id}/guests")
def list_wedding_guests(
    wedding_id: int,
    event_type: EventType = Query("reception"),
    search: str = Query(""),
    wheelchair: str = Query("All"),
    priority: str = Query("All"),
    sort: str = Query("created_at"),
    p: AuthPrincipal = Depends(require_organiser),
    db: Session = Depends(get_db),
):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    regs = db.scalars(select(GuestRegistration).where(GuestRegistration.wedding_id == wedding_id)).all()
    q = search.strip().lower()
    out = []
    for r in regs:
        d = _guest_dict(db, r)
        d["attendance_status"] = d["reception_status"] if event_type == "reception" else d["marriage_status"]
        if wheelchair == "Yes" and not d["has_wheelchair"]:
            continue
        if wheelchair == "No" and d["has_wheelchair"]:
            continue
        if priority == "Yes" and not d["priority_seating"]:
            continue
        if priority == "No" and d["priority_seating"]:
            continue
        if q:
            hay = f"{d['full_name']} {d['invitation_id']} {d['registration_id']} {d['phone']} {d['group_name']}".lower()
            if q not in hay:
                continue
        out.append(d)

    if sort == "name":
        out.sort(key=lambda x: x["full_name"].lower())
    elif sort == "attending":
        out.sort(key=lambda x: -x["attending_count"])
    elif sort == "priority":
        out.sort(key=lambda x: (not x["priority_seating"], x["full_name"].lower()))
    else:
        out.sort(key=lambda x: x["created_at"], reverse=True)

    return {"guests": out, "stats": compute_stats(db, wedding_id, event_type)}


@app.get("/api/guests/{guest_id}")
def get_guest(guest_id: int, p: AuthPrincipal = Depends(get_current_principal), db: Session = Depends(get_db)):
    reg = db.get(GuestRegistration, guest_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Guest not found.")
    if p.role == "guest":
        if not p.guest_registration or p.guest_registration.id != reg.id:
            raise HTTPException(status_code=403, detail="You can only access your own registration.")
    else:
        ensure_organiser_owns_wedding(db, p, reg.wedding_id)
    wedding = db.get(WeddingEvent, reg.wedding_id)
    return {
        "guest": _guest_dict(db, reg),
        "wedding": _wedding_dict(wedding, public_only=(p.role == "guest")) if wedding else None,
    }


@app.put("/api/guests/{guest_id}")
def update_guest(guest_id: int, body: GuestUpdateIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    reg = db.get(GuestRegistration, guest_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Guest not found.")
    ensure_organiser_owns_wedding(db, p, reg.wedding_id)
    data = body.model_dump(exclude_none=True)

    for k in ("full_name", "family_seating_pref", "food_preference", "attending_count", "family_count", "priority_seating", "cancelled"):
        if k in data:
            setattr(reg, k, data[k].strip() if isinstance(data[k], str) else data[k])
    if "phone" in data:
        new_ph = normalize_phone(data["phone"])
        existing_acc = db.scalar(
            select(GuestAccount).where(
                GuestAccount.wedding_id == reg.wedding_id,
                GuestAccount.phone == new_ph,
                GuestAccount.id != reg.guest_account_id,
            )
        )
        if existing_acc:
            raise HTTPException(status_code=409, detail="Another guest already uses this mobile number.")
        reg.phone = new_ph
        acc = db.get(GuestAccount, reg.guest_account_id)
        if acc:
            acc.phone = new_ph  # Keep login lookup atomically in sync!
    if "group_name" in data:
        gname = data["group_name"].strip()
        if gname:
            grp = db.scalar(select(GuestGroup).where(GuestGroup.wedding_id == reg.wedding_id, GuestGroup.name == gname))
            if not grp:
                grp = GuestGroup(wedding_id=reg.wedding_id, name=gname)
                db.add(grp)
                db.flush()
            reg.group_id = grp.id
        else:
            reg.group_id = None

    acc_req = db.scalar(select(AccessibilityRequirement).where(AccessibilityRequirement.guest_id == reg.id))
    if not acc_req:
        acc_req = AccessibilityRequirement(guest_id=reg.id)
        db.add(acc_req)
    for k in ("has_wheelchair", "wheelchair_count", "assistance_count", "accessible_guest_names", "accessibility_notes"):
        if k in data:
            setattr(acc_req, k, data[k])

    if data.get("cancelled"):
        # Release seats cleanly
        for a in db.scalars(select(SeatingAssignment).where(SeatingAssignment.guest_id == reg.id)).all():
            db.delete(a)
        for att in db.scalars(select(AttendanceRecord).where(AttendanceRecord.guest_id == reg.id)).all():
            att.status = "Cancelled"
        db.flush()
        sync_table_statuses(db, reg.wedding_id, "reception")
        sync_table_statuses(db, reg.wedding_id, "marriage")

    log_history(db, reg.wedding_id, "organiser", "GUEST_UPDATED", f"Updated {reg.full_name}", "both")
    db.commit()
    db.refresh(reg)
    return {"guest": _guest_dict(db, reg)}


@app.post("/api/weddings/{wedding_id}/walk-in", status_code=status.HTTP_201_CREATED)
def add_walk_in(wedding_id: int, body: WalkInIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    reg_id = _generate_reg_id(db)
    inv_id = f"WALK-{secrets.token_hex(3).upper()}"
    uniq_ph = f"WI-{secrets.token_hex(4)}"
    acc = GuestAccount(
        wedding_id=wedding_id,
        cognito_sub=f"walkin-{secrets.token_hex(8)}",
        auth_email=f"walkin-{wedding_id}-{reg_id.lower()}@guests.wedwise.invalid",
        phone=uniq_ph,
    )
    db.add(acc)
    db.flush()
    grp = db.scalar(select(GuestGroup).where(GuestGroup.wedding_id == wedding_id, GuestGroup.name == "Walk-in Guests"))
    if not grp:
        grp = GuestGroup(wedding_id=wedding_id, name="Walk-in Guests")
        db.add(grp)
        db.flush()
    reg = GuestRegistration(
        wedding_id=wedding_id,
        guest_account_id=acc.id,
        group_id=grp.id,
        registration_id=reg_id,
        invitation_id=inv_id,
        full_name=body.full_name.strip(),
        phone=normalize_phone(body.phone),
        attending_count=body.attending_count,
        family_count=max(0, body.attending_count - 1),
        is_walk_in=True,
    )
    db.add(reg)
    db.flush()
    wc_c = min(body.attending_count, body.wheelchair_count or 1) if body.has_wheelchair else 0
    db.add(AccessibilityRequirement(guest_id=reg.id, has_wheelchair=body.has_wheelchair, wheelchair_count=wc_c))
    now = datetime.now(timezone.utc)
    for et in ("reception", "marriage"):
        db.add(
            AttendanceRecord(
                wedding_id=wedding_id,
                guest_id=reg.id,
                event_type=et,
                status="Arrived" if et == body.event_type else "Registered",
                checked_in_method="walk-in" if et == body.event_type else "",
                checked_in_at=now if et == body.event_type else None,
            )
        )
    db.add(QrRegistrationRecord(wedding_id=wedding_id, guest_id=reg.id, qr_token=f"WWQR-{secrets.token_hex(8).upper()}"))
    db.commit()
    alloc = run_allocation(db, wedding_id, body.event_type, preserve_existing=True)
    return {"ok": True, "registration_id": reg_id, "allocation": alloc}


@app.get("/api/weddings/{wedding_id}/export-guests")
def export_guests(wedding_id: int, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)

    def _safe(v) -> str:
        s = "" if v is None else str(v)
        return ("'" + s) if (s and s[0] in ("=", "+", "-", "@", "\t", "\r")) else s

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Registration ID", "Invitation ID", "Full Name", "Phone", "Attending", "Group", "Wheelchair", "Priority", "Reception Status", "Reception Table", "Marriage Status", "Marriage Table"])
    for r in db.scalars(select(GuestRegistration).where(GuestRegistration.wedding_id == wedding_id).order_by(GuestRegistration.full_name)).all():
        d = _guest_dict(db, r)
        w.writerow([
            _safe(d["registration_id"]), _safe(d["invitation_id"]), _safe(d["full_name"]), _safe(d["phone"]),
            d["attending_count"], _safe(d["group_name"]), "Yes" if d["has_wheelchair"] else "No",
            "Yes" if d["priority_seating"] else "No", d["reception_status"], _safe(d["reception_assignment"]["summary"]),
            d["marriage_status"], _safe(d["marriage_assignment"]["summary"]),
        ])
    return Response(content=buf.getvalue().encode("utf-8"), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="wedwise-guests.csv"'})


# ---------- Seating Management ----------
@app.post("/api/weddings/{wedding_id}/allocate-seating")
def allocate_seating(wedding_id: int, body: AllocateIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    return run_allocation(db, wedding_id, body.event_type, preserve_existing=body.preserve_existing)


@app.post("/api/weddings/{wedding_id}/recalculate-seating")
def recalculate_seating(wedding_id: int, body: AllocateIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    return run_allocation(db, wedding_id, body.event_type, preserve_existing=False)


@app.get("/api/weddings/{wedding_id}/seating")
def get_seating(wedding_id: int, event_type: EventType = Query("reception"), p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    return serialize_seating_map(db, wedding_id, event_type)


@app.post("/api/weddings/{wedding_id}/move-guest")
def move_guest(wedding_id: int, body: ManualMoveIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    ok, msg, info = validate_and_move_guest(db, wedding_id, body.event_type, body.guest_id, body.target_table_id)
    if not ok:
        raise HTTPException(status_code=409, detail=msg)
    return {"ok": True, **info}


@app.put("/api/seating/{assignment_id}")
def update_assignment(assignment_id: int, body: MoveAssignmentIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    asg = db.get(SeatingAssignment, assignment_id)
    if not asg:
        raise HTTPException(status_code=404, detail="Seating assignment not found.")
    ensure_organiser_owns_wedding(db, p, asg.wedding_id)
    ev = body.event_type or asg.event_type
    ok, msg, info = validate_and_move_guest(db, asg.wedding_id, ev, asg.guest_id, body.target_table_id)
    if not ok:
        raise HTTPException(status_code=409, detail=msg)
    return {"ok": True, **info}


@app.post("/api/weddings/{wedding_id}/ai-recommendations")
def ai_recommendations(wedding_id: int, body: BedrockAdviceIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    w = ensure_organiser_owns_wedding(db, p, wedding_id)
    if body.focus == "gifts":
        gifts = db.scalars(select(GiftPreference).where(GiftPreference.wedding_id == wedding_id)).all()
        ctx = {
            "gift_notes": w.gift_notes,
            "existing_categories": list({g.category for g in gifts}),
            "existing_count": len(gifts),
        }
    else:
        ctx = anonymized_bedrock_context(db, wedding_id, body.event_type)
    return get_bedrock_advice(ctx, focus=body.focus, question=body.question)


# ---------- QR Check-In ----------
@app.get("/api/guests/{guest_id}/qr")
def get_guest_qr(guest_id: int, download: bool = Query(False), p: AuthPrincipal = Depends(get_current_principal), db: Session = Depends(get_db)):
    reg = db.get(GuestRegistration, guest_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Guest not found.")
    if p.role == "guest":
        if not p.guest_registration or p.guest_registration.id != reg.id:
            raise HTTPException(status_code=403, detail="You can only access your own QR code.")
    else:
        ensure_organiser_owns_wedding(db, p, reg.wedding_id)
    qr = db.scalar(select(QrRegistrationRecord).where(QrRegistrationRecord.guest_id == reg.id))
    if not qr:
        raise HTTPException(status_code=404, detail="QR record not found.")
    svg = render_qr_svg(f"WW|{reg.registration_id}|{qr.qr_token}", size_px=300)
    headers = {"Cache-Control": "private, max-age=300"}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="wedwise-qr-{reg.registration_id}.svg"'
    return Response(content=svg.encode("utf-8"), media_type="image/svg+xml; charset=utf-8", headers=headers)


def _perform_checkin(db: Session, wedding_id: int, reg: GuestRegistration, event_type: str, method: str) -> dict:
    if reg.cancelled:
        raise HTTPException(status_code=409, detail=f"{reg.full_name}'s registration is cancelled.")
    att = db.scalar(select(AttendanceRecord).where(AttendanceRecord.guest_id == reg.id, AttendanceRecord.event_type == event_type))
    asg = guest_assignment_summary(db, reg.id, event_type)
    if att and att.status == "Arrived":
        raise HTTPException(
            status_code=409,
            detail={
                "error": f"{reg.full_name} already checked in. Duplicate check-in prevented.",
                "already_checked_in": True,
                "assignment": asg,
            },
        )
    now = datetime.now(timezone.utc)
    if not att:
        att = AttendanceRecord(wedding_id=wedding_id, guest_id=reg.id, event_type=event_type)
        db.add(att)
    att.status = "Arrived"
    att.checked_in_method = method
    att.checked_in_at = now
    qr = db.scalar(select(QrRegistrationRecord).where(QrRegistrationRecord.guest_id == reg.id))
    if qr and method == "qr":
        qr.last_scanned_at = now
    log_history(db, wedding_id, "organiser", "GUEST_CHECKED_IN", f"{reg.full_name} ({reg.registration_id}) via {method} — {asg['summary']}", event_type)
    db.commit()
    return {"ok": True, "guest": _guest_dict(db, reg), "assignment": asg}


@app.post("/api/checkin/scan")
def checkin_scan(body: CheckInScanIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    if not p.organiser:
        raise HTTPException(status_code=403, detail="Organiser access required.")
    wids = [w.id for w in db.scalars(select(WeddingEvent).where(WeddingEvent.organiser_id == p.organiser.id)).all()]
    raw = body.qr_payload.strip()
    parts = raw.split("|")
    if len(parts) >= 3 and parts[0] == "WW":
        reg_id, tok = parts[1].strip(), parts[2].strip()
        row = db.execute(
            select(GuestRegistration, QrRegistrationRecord)
            .join(QrRegistrationRecord, QrRegistrationRecord.guest_id == GuestRegistration.id)
            .where(
                GuestRegistration.wedding_id.in_(wids),
                GuestRegistration.registration_id == reg_id,
                QrRegistrationRecord.qr_token == tok,
            )
        ).first()
        reg = row[0] if row else None
    else:
        up = raw.upper()
        reg = db.scalar(
            select(GuestRegistration).where(
                GuestRegistration.wedding_id.in_(wids),
                (GuestRegistration.registration_id == up) | (GuestRegistration.invitation_id == up),
            )
        )
    if not reg:
        raise HTTPException(status_code=404, detail="Invalid QR code for your wedding.")
    return _perform_checkin(db, reg.wedding_id, reg, body.event_type, "qr")


@app.post("/api/checkin/manual")
def checkin_manual(body: CheckInManualIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    if body.guest_id:
        reg = db.get(GuestRegistration, body.guest_id)
    elif body.registration_id:
        up = body.registration_id.strip().upper()
        wids = [w.id for w in db.scalars(select(WeddingEvent).where(WeddingEvent.organiser_id == p.organiser.id)).all()]
        reg = db.scalar(
            select(GuestRegistration).where(
                GuestRegistration.wedding_id.in_(wids),
                (GuestRegistration.registration_id == up) | (GuestRegistration.invitation_id == up),
            )
        )
    else:
        raise HTTPException(status_code=400, detail="Provide guest_id or registration_id.")
    if not reg:
        raise HTTPException(status_code=404, detail="Guest not found.")
    ensure_organiser_owns_wedding(db, p, reg.wedding_id)
    return _perform_checkin(db, reg.wedding_id, reg, body.event_type, "manual")


@app.get("/api/weddings/{wedding_id}/checkin/search")
def checkin_search(wedding_id: int, q: str = Query(""), event_type: EventType = Query("reception"), p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    term = q.strip().lower()
    if len(term) < 2:
        return {"results": []}
    regs = db.scalars(select(GuestRegistration).where(GuestRegistration.wedding_id == wedding_id)).all()
    results = []
    for r in regs:
        hay = f"{r.full_name} {r.invitation_id} {r.registration_id} {r.phone}".lower()
        if term in hay:
            d = _guest_dict(db, r, include_assignments=False)
            d["assignment"] = guest_assignment_summary(db, r.id, event_type)
            results.append(d)
    return {"results": results[:20]}


# ---------- Tables, Emergency & Damage Alerts ----------
@app.post("/api/tables", status_code=status.HTTP_201_CREATED)
def create_table(body: TableCreateIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, body.wedding_id)
    if body.wheelchair_capacity > body.capacity:
        raise HTTPException(status_code=400, detail="Wheelchair capacity cannot exceed table capacity.")
    tcode = body.table_code.strip().upper()
    if db.scalar(select(EventTable.id).where(EventTable.wedding_id == body.wedding_id, EventTable.event_type == body.event_type, EventTable.table_code == tcode)):
        raise HTTPException(status_code=409, detail="Table code already exists for this event.")
    tbl = EventTable(
        wedding_id=body.wedding_id,
        event_type=body.event_type,
        table_code=tcode,
        label=body.label.strip(),
        row_group=body.row_group.strip(),
        capacity=body.capacity,
        wheelchair_capacity=body.wheelchair_capacity,
        is_priority_zone=body.is_priority_zone,
        is_emergency=body.is_emergency,
        emergency_approved=False,
        condition_status="Available",
    )
    db.add(tbl)
    db.flush()
    create_seats_for_table(db, tbl)
    db.commit()
    db.refresh(tbl)
    return {"table": {"id": tbl.id, "table_code": tbl.table_code, "event_type": tbl.event_type, "capacity": tbl.capacity, "wheelchair_capacity": tbl.wheelchair_capacity}}


@app.put("/api/tables/{table_id}/status")
def update_table_status(table_id: int, body: TableStatusIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    tbl = db.get(EventTable, table_id)
    if not tbl:
        raise HTTPException(status_code=404, detail="Table not found.")
    ensure_organiser_owns_wedding(db, p, tbl.wedding_id)
    tbl.condition_status = body.condition_status
    tbl.condition_note = body.condition_note.strip()
    alert = None
    if body.condition_status not in USABLE_STATUSES:
        plan = build_damage_plan(db, tbl.wedding_id, tbl.event_type, tbl.id)
        affected = len({item["guest_id"] for item in plan})
        rep = TableConditionReport(
            wedding_id=tbl.wedding_id,
            event_type=tbl.event_type,
            table_id=tbl.id,
            reported_condition=body.condition_status,
            severity="High",
            affected_guests_count=affected,
            issue_note=body.condition_note or f"Table marked {body.condition_status}",
            proposed_plan_json=json.dumps(plan),
            status="Open",
        )
        db.add(rep)
        db.flush()
        log_history(db, tbl.wedding_id, "organiser", "TABLE_DAMAGE_ALERT", f"{tbl.table_code} marked {body.condition_status} ({affected} guest group(s))", tbl.event_type)
        db.commit()
        db.refresh(rep)
        alert = serialize_damage_report(rep, tbl)
    else:
        log_history(db, tbl.wedding_id, "organiser", "TABLE_CONDITION_UPDATED", f"{tbl.table_code} -> {body.condition_status}", tbl.event_type)
        db.commit()
    return {"ok": True, "condition_status": tbl.condition_status, "alert": alert}


@app.get("/api/weddings/{wedding_id}/emergencies")
def get_emergencies(wedding_id: int, event_type: EventType = Query("reception"), p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    em_tables = db.scalars(
        select(EventTable).where(EventTable.wedding_id == wedding_id, EventTable.event_type == event_type, EventTable.is_emergency == True).order_by(EventTable.id)  # noqa: E712
    ).all()
    reqs = db.scalars(
        select(EmergencyRequest).where(EmergencyRequest.wedding_id == wedding_id, EmergencyRequest.event_type == event_type).order_by(EmergencyRequest.id.desc())
    ).all()
    tbl_map = {t.id: t for t in em_tables}
    return {
        "event_type": event_type,
        "stats": compute_stats(db, wedding_id, event_type),
        "emergency_tables": [{"id": t.id, "table_code": t.table_code, "label": t.label, "capacity": t.capacity, "emergency_approved": t.emergency_approved, "condition_note": t.condition_note} for t in em_tables],
        "requests": [{"id": r.id, "table_id": r.table_id, "table_code": tbl_map[r.table_id].table_code if r.table_id in tbl_map else "", "capacity": tbl_map[r.table_id].capacity if r.table_id in tbl_map else 0, "requested_reason": r.requested_reason, "status": r.status, "created_at": r.created_at.isoformat()} for r in reqs],
    }


@app.get("/api/weddings/{wedding_id}/damage-alerts")
def get_damage_alerts(wedding_id: int, event_type: EventType = Query("reception"), p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    tables = db.scalars(select(EventTable).where(EventTable.wedding_id == wedding_id, EventTable.event_type == event_type).order_by(EventTable.is_emergency, EventTable.id)).all()
    tbl_map = {t.id: t for t in tables}
    reps = db.scalars(select(TableConditionReport).where(TableConditionReport.wedding_id == wedding_id, TableConditionReport.event_type == event_type).order_by(TableConditionReport.id.desc())).all()
    return {
        "event_type": event_type,
        "alerts": [serialize_damage_report(r, tbl_map[r.table_id]) for r in reps if r.table_id in tbl_map],
        "tables": [{"id": t.id, "table_code": t.table_code, "label": t.label, "capacity": t.capacity, "condition_status": t.condition_status, "condition_note": t.condition_note} for t in tables],
    }


@app.post("/api/weddings/{wedding_id}/emergency-seating")
def handle_emergency_seating(wedding_id: int, body: EmergencyActionIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    now = datetime.now(timezone.utc)

    if body.action == "approve_damage_plan":
        if not body.report_id:
            raise HTTPException(status_code=400, detail="report_id is required.")
        rep = db.scalar(select(TableConditionReport).where(TableConditionReport.id == body.report_id, TableConditionReport.wedding_id == wedding_id, TableConditionReport.status == "Open"))
        if not rep:
            raise HTTPException(status_code=404, detail="Open damage alert not found.")
        plan = build_damage_plan(db, wedding_id, rep.event_type, rep.table_id)
        if any(not item["validated"] for item in plan):
            raise HTTPException(status_code=409, detail="Insufficient compatible vacant seats. Approve an emergency table first.")
        for item in plan:
            asg = db.get(SeatingAssignment, item["assignment_id"])
            if asg:
                asg.table_id = item["to_table_id"]
                asg.seat_id = item["to_seat_id"]
                asg.seat_number = item["to_seat"]
                asg.assigned_by = "DamageRecovery"
                asg.note = "Moved after organiser-approved damage alert"
        rep.status = "Resolved"
        rep.proposed_plan_json = json.dumps(plan)
        rep.resolved_at = now
        db.flush()
        sync_table_statuses(db, wedding_id, rep.event_type)
        log_history(db, wedding_id, "organiser", "DAMAGE_REASSIGN_APPROVED", f"Moved {len(plan)} seat(s) for alert #{rep.id}", rep.event_type)
        db.commit()
        return {"ok": True, "moved_seats": len(plan), "plan": plan}

    table_id = body.table_id
    ev_type = body.event_type
    if body.request_id:
        req = db.scalar(select(EmergencyRequest).where(EmergencyRequest.id == body.request_id, EmergencyRequest.wedding_id == wedding_id))
        if not req:
            raise HTTPException(status_code=404, detail="Emergency request not found.")
        req.status = "Approved" if body.action == "approve" else "Rejected"
        req.resolved_at = now
        table_id = req.table_id
        ev_type = req.event_type
    if not table_id:
        raise HTTPException(status_code=400, detail="Target emergency table_id is required.")
    tbl = db.scalar(select(EventTable).where(EventTable.id == table_id, EventTable.wedding_id == wedding_id, EventTable.is_emergency == True))  # noqa: E712
    if not tbl:
        raise HTTPException(status_code=404, detail="Emergency table not found.")
    if body.action == "approve":
        tbl.emergency_approved = True
        tbl.condition_note = "Approved emergency table"
        db.commit()
        alloc = run_allocation(db, wedding_id, ev_type, preserve_existing=True)
        return {"ok": True, "decision": "Approved", "allocation": alloc}
    tbl.emergency_approved = False
    tbl.condition_note = "Rejected by organiser"
    log_history(db, wedding_id, "organiser", "EMERGENCY_REJECTED", f"Rejected {tbl.table_code}", ev_type)
    db.commit()
    return {"ok": True, "decision": "Rejected"}


# ---------- Gift Preferences (S3 Private Presigned URLs) & Announcements ----------
@app.get("/api/weddings/{wedding_id}/gifts")
def list_gifts(wedding_id: int, p: AuthPrincipal = Depends(get_current_principal), db: Session = Depends(get_db)):
    w = ensure_member_of_wedding(db, p, wedding_id)
    gifts = db.scalars(select(GiftPreference).where(GiftPreference.wedding_id == wedding_id).order_by(GiftPreference.id.desc())).all()
    return {"gift_notes": w.gift_notes, "categories": GIFT_CATEGORIES, "s3_configured": settings.s3_configured, "gifts": [_gift_dict(g) for g in gifts]}


@app.post("/api/weddings/{wedding_id}/gifts/presign-upload")
def presign_gift_upload(wedding_id: int, body: GiftUploadPresignIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    try:
        return create_presigned_upload(wedding_id, body.filename, body.content_type, body.file_size_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/weddings/{wedding_id}/gifts", status_code=status.HTTP_201_CREATED)
def create_gift(wedding_id: int, body: GiftIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    if body.s3_image_key and not body.s3_image_key.startswith(f"weddings/{wedding_id}/gifts/"):
        raise HTTPException(status_code=400, detail="Invalid S3 key for this wedding.")
    g = GiftPreference(
        wedding_id=wedding_id,
        title=body.title.strip(),
        category=body.category.strip(),
        description=body.description.strip(),
        optional_link=body.optional_link.strip(),
        s3_image_key=body.s3_image_key,
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return {"gift": _gift_dict(g)}


@app.put("/api/gifts/{gift_id}")
def update_gift(gift_id: int, body: GiftIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    g = db.get(GiftPreference, gift_id)
    if not g:
        raise HTTPException(status_code=404, detail="Gift item not found.")
    ensure_organiser_owns_wedding(db, p, g.wedding_id)
    if body.s3_image_key and not body.s3_image_key.startswith(f"weddings/{g.wedding_id}/gifts/"):
        raise HTTPException(status_code=400, detail="Invalid S3 key for this wedding.")
    g.title = body.title.strip()
    g.category = body.category.strip()
    g.description = body.description.strip()
    g.optional_link = body.optional_link.strip()
    if body.s3_image_key is not None:
        g.s3_image_key = body.s3_image_key or None
    db.commit()
    db.refresh(g)
    return {"gift": _gift_dict(g)}


@app.delete("/api/gifts/{gift_id}")
def delete_gift(gift_id: int, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    g = db.get(GiftPreference, gift_id)
    if not g:
        raise HTTPException(status_code=404, detail="Gift item not found.")
    ensure_organiser_owns_wedding(db, p, g.wedding_id)
    db.delete(g)
    db.commit()
    return {"ok": True}


@app.get("/api/weddings/{wedding_id}/announcements")
def list_announcements(wedding_id: int, p: AuthPrincipal = Depends(get_current_principal), db: Session = Depends(get_db)):
    ensure_member_of_wedding(db, p, wedding_id)
    anns = db.scalars(select(Announcement).where(Announcement.wedding_id == wedding_id).order_by(Announcement.id.desc())).all()
    return {"announcements": [{"id": a.id, "event_type": a.event_type, "title": a.title, "body": a.body, "created_at": a.created_at.isoformat()} for a in anns]}


@app.post("/api/weddings/{wedding_id}/announcements", status_code=status.HTTP_201_CREATED)
def create_announcement(wedding_id: int, body: AnnouncementIn, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    ensure_organiser_owns_wedding(db, p, wedding_id)
    a = Announcement(wedding_id=wedding_id, event_type=body.event_type, title=body.title.strip(), body=body.body.strip())
    db.add(a)
    db.commit()
    db.refresh(a)
    return {"announcement": {"id": a.id, "event_type": a.event_type, "title": a.title, "body": a.body, "created_at": a.created_at.isoformat()}}


@app.delete("/api/announcements/{ann_id}")
def delete_announcement(ann_id: int, p: AuthPrincipal = Depends(require_organiser), db: Session = Depends(get_db)):
    a = db.get(Announcement, ann_id)
    if not a:
        raise HTTPException(status_code=404, detail="Announcement not found.")
    ensure_organiser_owns_wedding(db, p, a.wedding_id)
    db.delete(a)
    db.commit()
    return {"ok": True}
