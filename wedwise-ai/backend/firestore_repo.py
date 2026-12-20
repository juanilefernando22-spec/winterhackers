"""Firestore data access layer & AI seating constraint engine for WedWise AI.

Security guarantees:
  - ZERO passwords or password hashes stored in Firestore (Firebase Auth handles all credentials).
  - Every wedding's data is strictly isolated under `weddings/{wedding_id}/...`.
  - Organiser wedding codes are validated exclusively on the backend via `wedding_codes/{code}`.
  - Guest lookup keys are SHA-256 hashed inside `guest_lookups` (backend Admin SDK only).
  - Deterministic `seat_assignments` doc IDs (`{event_type}__{table_id}__{seat_number}`) make
    physical seat double-booking structurally impossible.
  - Guests only ever receive their own `guest_assignments/{guest_uid}` summary doc.
"""
import csv
import hashlib
import io
import secrets
from datetime import datetime, timezone

from google.cloud import firestore as gcf

from .auth import (
    generate_qr_token,
    normalize_phone,
    validate_email,
    validate_optional_url,
    validate_password_strength,
    validate_phone,
)
from .firebase_app import (
    FirebaseAuthError,
    get_auth_client,
    get_firestore,
    mint_custom_token,
    verify_password_with_firebase,
)

ALPHANUM = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
EVENT_TYPES = {"reception", "marriage"}
CONDITIONS = {"Available", "Occupied", "Damaged", "Under Maintenance", "Unavailable"}
USABLE_STATUSES = ("Available", "Occupied")
GIFT_CATEGORIES = [
    "Home Appliances",
    "Kitchen Equipment",
    "Furniture",
    "Gift Vouchers",
    "Home Decoration Items",
    "Custom Gifts",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _lookup_doc_id(kind: str, value: str) -> str:
    digest = hashlib.sha256(f"{kind}:{value}".encode("utf-8")).hexdigest()[:32]
    return f"{kind}_{digest}"


def _synth_guest_email(wedding_id: str, reg_id: str) -> str:
    safe_wid = "".join(ch for ch in wedding_id.lower() if ch.isalnum() or ch in ("-", "_"))
    safe_rid = "".join(ch for ch in reg_id.lower() if ch.isalnum() or ch in ("-", "_"))
    return f"g-{safe_wid}-{safe_rid}@guests.wedwise.invalid"


def _strip_private(d: dict | None) -> dict:
    if not d:
        return {}
    out = dict(d)
    for k in ("password", "password_hash", "plain_password"):
        out.pop(k, None)
    return out


def safe_wedding_public(w: dict) -> dict:
    return {
        "id": w.get("id"),
        "wedding_code": w.get("wedding_code", ""),
        "wedding_name": w.get("wedding_name", ""),
        "couple_names": w.get("couple_names", ""),
        "wedding_date": w.get("wedding_date", ""),
        "marriage_time": w.get("marriage_time", "09:30"),
        "marriage_venue": w.get("marriage_venue", ""),
        "reception_date": w.get("reception_date", ""),
        "reception_time": w.get("reception_time", "19:00"),
        "reception_venue": w.get("reception_venue", ""),
        "gift_notes": w.get("gift_notes", ""),
    }


def _wedding_ref(db, wedding_id: str):
    return db.collection("weddings").document(wedding_id)


def _log_audit(db, wedding_id: str, actor_role: str, action: str, details: str = "", event_type: str = "reception") -> None:
    _wedding_ref(db, wedding_id).collection("audit_logs").add(
        {
            "event_type": event_type,
            "actor_role": actor_role,
            "action": action,
            "details": (details or "")[:500],
            "created_at": utc_now_iso(),
        }
    )


def _generate_unique_wedding_code(db, year: int = 2026) -> str:
    for _ in range(100):
        suffix = "".join(secrets.choice(ALPHANUM) for _ in range(5))
        code = f"WED-{year}-{suffix}"
        if not db.collection("wedding_codes").document(code).get().exists:
            return code
    return f"WED-{year}-{secrets.token_hex(3).upper()}"


def _generate_unique_reg_id(db, wedding_id: str) -> str:
    col = _wedding_ref(db, wedding_id).collection("guest_lookups")
    for _ in range(100):
        num = secrets.randbelow(89999) + 10000
        rid = f"WWG-2026-{num}"
        if not col.document(_lookup_doc_id("reg", rid)).get().exists:
            return rid
    return f"WWG-{secrets.token_hex(4).upper()}"


def _table_doc_id(event_type: str, table_code: str) -> str:
    return f"{event_type}__{table_code.upper()}"


def _assignment_doc_id(event_type: str, table_id: str, seat_number: int) -> str:
    return f"{event_type}__{table_id}__{int(seat_number)}"


def _create_tables_batch(db, wedding_id: str, event_type: str, normal_count: int, seats_per_table: int, wheelchair_spaces: int, emergency_count: int = 0) -> None:
    now = utc_now_iso()
    prefix = "R" if event_type == "reception" else "M"
    cols = 4
    remaining_wc = max(0, int(wheelchair_spaces))
    priority_count = max(2, min(4, normal_count // 2))
    tables_col = _wedding_ref(db, wedding_id).collection("tables")

    batch = db.batch()
    created_normal = []
    for idx in range(normal_count):
        col = idx % cols
        row = idx // cols
        is_priority = idx < priority_count
        wc_here = 0
        if remaining_wc > 0 and (is_priority or row == 0 or col in (0, cols - 1)):
            wc_here = min(2, remaining_wc, max(1, seats_per_table // 4))
            remaining_wc -= wc_here
        row_label = "Front Row" if is_priority else ("Middle" if row < 2 else "Garden Wing")
        code = f"{prefix}-T{idx + 1}"
        tid = _table_doc_id(event_type, code)
        doc = {
            "id": tid,
            "wedding_id": wedding_id,
            "event_type": event_type,
            "table_code": code,
            "label": f"Table {idx + 1}" + (" · Royal Front" if is_priority else ""),
            "row_group": row_label,
            "pos_x": col,
            "pos_y": row,
            "order_index": idx,
            "capacity": int(seats_per_table),
            "wheelchair_capacity": int(wc_here),
            "is_priority_zone": bool(is_priority),
            "is_emergency": False,
            "emergency_approved": False,
            "condition_status": "Available",
            "condition_note": "",
            "updated_at": now,
        }
        created_normal.append(doc)

    # Distribute leftover wheelchair spaces to first accessible tables
    if remaining_wc > 0:
        for doc in sorted(created_normal, key=lambda d: (not d["is_priority_zone"], d["order_index"])):
            if remaining_wc <= 0:
                break
            can_add = max(0, (doc["capacity"] - 1) - doc["wheelchair_capacity"])
            add = min(remaining_wc, can_add)
            if add > 0:
                doc["wheelchair_capacity"] += add
                remaining_wc -= add

    for doc in created_normal:
        batch.set(tables_col.document(doc["id"]), doc)

    base_row = (normal_count + cols - 1) // cols
    for idx in range(emergency_count):
        code = f"{prefix}-E{idx + 1}"
        tid = _table_doc_id(event_type, code)
        batch.set(
            tables_col.document(tid),
            {
                "id": tid,
                "wedding_id": wedding_id,
                "event_type": event_type,
                "table_code": code,
                "label": f"Emergency Table {idx + 1}",
                "row_group": "Emergency Reserve",
                "pos_x": idx % cols,
                "pos_y": base_row + (idx // cols),
                "order_index": 1000 + idx,
                "capacity": int(seats_per_table),
                "wheelchair_capacity": 0,
                "is_priority_zone": False,
                "is_emergency": True,
                "emergency_approved": False,
                "condition_status": "Available",
                "condition_note": "Awaiting organiser approval",
                "updated_at": now,
            },
        )
    batch.commit()


# ---------- Auth & Wedding Code Validation ----------
def validate_wedding_code(code: str) -> dict | None:
    clean = (code or "").strip().upper()
    if not clean:
        return None
    db = get_firestore()
    mapping = db.collection("wedding_codes").document(clean).get()
    if not mapping.exists:
        return None
    wid = mapping.to_dict().get("wedding_id")
    if not wid:
        return None
    wsnap = _wedding_ref(db, wid).get()
    if not wsnap.exists:
        return None
    w = wsnap.to_dict()
    w["id"] = wsnap.id
    return safe_wedding_public(w)


def get_auth_profile(decoded_token: dict) -> dict:
    db = get_firestore()
    uid = decoded_token.get("uid")
    role = decoded_token.get("role")
    wid = decoded_token.get("wedding_id")
    if not uid or not role or not wid:
        return {"authenticated": False, "role": None, "user": None, "wedding": None}

    wsnap = _wedding_ref(db, wid).get()
    if not wsnap.exists:
        return {"authenticated": False, "role": None, "user": None, "wedding": None}
    w = wsnap.to_dict()
    w["id"] = wsnap.id

    if role == "organiser":
        if w.get("organiser_uid") != uid:
            return {"authenticated": False, "role": None, "user": None, "wedding": None}
        osnap = db.collection("organisers").document(uid).get()
        if not osnap.exists:
            return {"authenticated": False, "role": None, "user": None, "wedding": None}
        org = _strip_private(osnap.to_dict())
        org["id"] = uid
        return {"authenticated": True, "role": "organiser", "user": org, "wedding": w}

    if role == "guest":
        gsnap = _wedding_ref(db, wid).collection("guests").document(uid).get()
        if not gsnap.exists:
            return {"authenticated": False, "role": None, "user": None, "wedding": None}
        guest = _strip_private(gsnap.to_dict())
        guest["id"] = uid
        guest["uid"] = uid
        guest["qr_url"] = f"/api/qr/{guest['registration_id']}"
        guest["qr_download_url"] = f"/api/qr/{guest['registration_id']}?download=1"
        return {"authenticated": True, "role": "guest", "user": guest, "wedding": safe_wedding_public(w)}

    return {"authenticated": False, "role": None, "user": None, "wedding": None}


def register_organiser_and_wedding(body: dict, forced_wedding_code: str | None = None) -> tuple[int, dict]:
    full_name = (body.get("full_name") or "").strip()
    email = (body.get("email") or "").strip().lower()
    phone = normalize_phone(body.get("phone") or "")
    password = body.get("password") or ""
    wedding_name = (body.get("wedding_name") or "").strip()
    couple_names = (body.get("couple_names") or "").strip()
    wedding_date = (body.get("wedding_date") or "").strip()
    marriage_time = (body.get("marriage_time") or "09:30").strip()
    marriage_venue = (body.get("marriage_venue") or "").strip()
    reception_date = (body.get("reception_date") or wedding_date).strip()
    reception_time = (body.get("reception_time") or "19:00").strip()
    reception_venue = (body.get("reception_venue") or marriage_venue).strip()
    gift_notes = (body.get("gift_notes") or "").strip()[:500]

    try:
        tables_count = max(1, min(40, int(body.get("normal_tables_count") or 6)))
        seats_per = max(2, min(20, int(body.get("seats_per_table") or 8)))
        wc_spaces = max(0, min(40, int(body.get("wheelchair_spaces") or 2)))
        em_tables = max(0, min(10, int(body.get("emergency_tables_count") or 2)))
        total_cap = max(tables_count * seats_per, int(body.get("total_capacity") or tables_count * seats_per))
    except (TypeError, ValueError):
        return 400, {"error": "Table counts and seating capacity must be valid numbers."}

    if len(full_name) < 2 or not validate_email(email) or not validate_phone(phone):
        return 400, {"error": "Please enter valid organiser name, email, and phone."}
    ok, msg = validate_password_strength(password)
    if not ok:
        return 400, {"error": msg}
    if not wedding_name or not couple_names or not wedding_date or not marriage_venue:
        return 400, {"error": "Wedding name, couple names, date, and venues are required."}

    fb_auth = get_auth_client()
    db = get_firestore()

    # Check if organiser email already exists in Firebase Auth
    try:
        fb_auth.get_user_by_email(email)
        return 409, {"error": "An organiser account with this email already exists."}
    except fb_auth.UserNotFoundError:
        pass

    wcode = (forced_wedding_code or "").strip().upper() or _generate_unique_wedding_code(db)
    if db.collection("wedding_codes").document(wcode).get().exists:
        return 409, {"error": f"Wedding code {wcode} is already in use."}

    wid = f"wed_{secrets.token_hex(8)}"
    now = utc_now_iso()
    user_record = fb_auth.create_user(email=email, password=password, display_name=full_name)
    uid = user_record.uid
    claims = {"role": "organiser", "wedding_id": wid, "wedding_code": wcode}

    try:
        fb_auth.set_custom_user_claims(uid, claims)
        org_doc = {
            "id": uid,
            "uid": uid,
            "full_name": full_name,
            "email": email,
            "phone": phone,
            "role": "organiser",
            "wedding_ids": [wid],
            "created_at": now,
        }
        wedding_doc = {
            "id": wid,
            "organiser_uid": uid,
            "wedding_code": wcode,
            "wedding_name": wedding_name,
            "couple_names": couple_names,
            "wedding_date": wedding_date,
            "marriage_time": marriage_time,
            "marriage_venue": marriage_venue,
            "reception_date": reception_date,
            "reception_time": reception_time,
            "reception_venue": reception_venue,
            "total_capacity": total_cap,
            "normal_tables_count": tables_count,
            "seats_per_table": seats_per,
            "wheelchair_spaces": wc_spaces,
            "emergency_tables_count": em_tables,
            "emergency_seats_count": em_tables * seats_per,
            "marriage_tables_count": tables_count,
            "marriage_seats_per_table": seats_per,
            "marriage_wheelchair_spaces": wc_spaces,
            "gift_notes": gift_notes,
            "created_at": now,
            "updated_at": now,
        }

        batch = db.batch()
        batch.set(db.collection("organisers").document(uid), org_doc)
        batch.set(
            db.collection("wedding_codes").document(wcode),
            {
                "wedding_id": wid,
                "organiser_uid": uid,
                "wedding_code": wcode,
                "created_at": now,
            },
        )
        batch.set(_wedding_ref(db, wid), wedding_doc)
        batch.commit()

        _create_tables_batch(db, wid, "reception", tables_count, seats_per, wc_spaces, em_tables)
        _create_tables_batch(db, wid, "marriage", tables_count, seats_per, wc_spaces, em_tables)
        _log_audit(db, wid, "organiser", "WEDDING_CREATED", f"Created wedding {wedding_name} ({wcode})", "both")

        custom_token = mint_custom_token(uid, claims)
        return 201, {
            "role": "organiser",
            "user": org_doc,
            "wedding": wedding_doc,
            "custom_token": custom_token,
        }
    except Exception:
        # Clean up Auth user if Firestore provisioning fails
        try:
            fb_auth.delete_user(uid)
        except Exception:
            pass
        raise


def login_organiser(email: str, password: str, wedding_code: str = "") -> tuple[int, dict]:
    clean_email = (email or "").strip().lower()
    wcode = (wedding_code or "").strip().upper()
    if not clean_email or not password:
        return 400, {"error": "Email and password are required."}

    try:
        auth_res = verify_password_with_firebase(clean_email, password)
    except FirebaseAuthError:
        return 401, {"error": "Invalid organiser email or password."}

    uid = auth_res["localId"]
    db = get_firestore()
    fb_auth = get_auth_client()

    osnap = db.collection("organisers").document(uid).get()
    if not osnap.exists:
        return 403, {"error": "This account is not registered as a wedding organiser."}

    org = _strip_private(osnap.to_dict())
    org["id"] = uid

    if wcode:
        msnap = db.collection("wedding_codes").document(wcode).get()
        if not msnap.exists or msnap.to_dict().get("organiser_uid") != uid:
            return 404, {"error": "No matching wedding event found for this organiser code."}
        wid = msnap.to_dict()["wedding_id"]
        wsnap = _wedding_ref(db, wid).get()
    else:
        wedding_ids = org.get("wedding_ids") or []
        if not wedding_ids:
            return 404, {"error": "No wedding event linked to this organiser account."}
        wsnap = _wedding_ref(db, wedding_ids[-1]).get()

    if not wsnap.exists:
        return 404, {"error": "Wedding record not found."}
    wedding = wsnap.to_dict()
    wedding["id"] = wsnap.id

    claims = {"role": "organiser", "wedding_id": wedding["id"], "wedding_code": wedding["wedding_code"]}
    fb_auth.set_custom_user_claims(uid, claims)
    custom_token = mint_custom_token(uid, claims)
    return 200, {
        "role": "organiser",
        "user": org,
        "wedding": wedding,
        "custom_token": custom_token,
    }


def register_guest(body: dict, override_reg_id: str | None = None, pre_status: str = "Registered") -> tuple[int, dict]:
    wcode = (body.get("wedding_code") or "").strip().upper()
    full_name = (body.get("full_name") or "").strip()
    inv_id = (body.get("invitation_id") or "").strip().upper()
    phone = normalize_phone(body.get("phone") or "")
    password = body.get("password") or ""
    try:
        attending = max(1, min(20, int(body.get("attending_count") or 1)))
        family = max(0, min(19, int(body.get("family_count") if body.get("family_count") is not None else max(0, attending - 1))))
    except (TypeError, ValueError):
        return 400, {"error": "Attendance counts must be valid numbers."}
    has_wc = bool(body.get("has_wheelchair", False))
    wc_count = max(0, min(attending, int(body.get("wheelchair_count") or (1 if has_wc else 0)))) if has_wc else 0
    assist_count = max(0, min(attending, int(body.get("assistance_count") or 0))) if has_wc else 0
    acc_names = (body.get("accessible_guest_names") or "").strip()[:300]
    acc_notes = (body.get("accessibility_notes") or "").strip()[:400]
    food = (body.get("food_preference") or "Vegetarian").strip()[:80]
    grp_name = (body.get("group_name") or "").strip()[:100]
    fam_pref = (body.get("family_seating_pref") or "").strip()[:200]
    priority_seating = bool(body.get("priority_seating", False))

    if not wcode or len(full_name) < 2 or not inv_id or not validate_phone(phone):
        return 400, {"error": "Wedding code, full name, invitation ID, and valid mobile number are required."}
    ok, msg = validate_password_strength(password)
    if not ok:
        return 400, {"error": msg}

    db = get_firestore()
    fb_auth = get_auth_client()

    # Validate organiser wedding code strictly on the backend
    code_snap = db.collection("wedding_codes").document(wcode).get()
    if not code_snap.exists:
        return 404, {"error": "Invalid Wedding Code. Please verify with the wedding organiser."}
    wid = code_snap.to_dict()["wedding_id"]
    wsnap = _wedding_ref(db, wid).get()
    if not wsnap.exists:
        return 404, {"error": "Wedding event no longer exists."}
    wedding = wsnap.to_dict()
    wedding["id"] = wid

    lookups = _wedding_ref(db, wid).collection("guest_lookups")
    inv_key = _lookup_doc_id("inv", inv_id)
    phone_key = _lookup_doc_id("phone", phone)

    if lookups.document(inv_key).get().exists:
        return 409, {"error": "This Invitation ID is already registered for this wedding."}
    if lookups.document(phone_key).get().exists:
        return 409, {"error": "This mobile number is already registered for this wedding."}

    reg_id = override_reg_id or _generate_unique_reg_id(db, wid)
    reg_key = _lookup_doc_id("reg", reg_id.upper())
    qr_tok = generate_qr_token()
    synth_email = _synth_guest_email(wid, reg_id)
    now = utc_now_iso()

    user_record = fb_auth.create_user(email=synth_email, password=password, display_name=full_name)
    uid = user_record.uid
    claims = {"role": "guest", "wedding_id": wid, "wedding_code": wcode, "guest_id": reg_id}

    try:
        fb_auth.set_custom_user_claims(uid, claims)
        guest_doc = {
            "id": uid,
            "uid": uid,
            "wedding_id": wid,
            "registration_id": reg_id,
            "qr_token": qr_tok,
            "invitation_id": inv_id,
            "full_name": full_name,
            "phone": phone,
            "attending_count": attending,
            "family_count": family,
            "group_name": grp_name,
            "family_seating_pref": fam_pref,
            "has_wheelchair": has_wc,
            "wheelchair_count": wc_count,
            "assistance_count": assist_count,
            "accessible_guest_names": acc_names,
            "accessibility_notes": acc_notes,
            "food_preference": food,
            "priority_seating": priority_seating,
            "is_walk_in": False,
            "cancelled": False,
            "reception_status": pre_status,
            "reception_checked_in_at": now if pre_status == "Arrived" else None,
            "marriage_status": "Registered",
            "marriage_checked_in_at": None,
            "created_at": now,
            "updated_at": now,
        }

        batch = db.batch()
        batch.set(_wedding_ref(db, wid).collection("guests").document(uid), guest_doc)
        lookup_payload = {"uid": uid, "auth_email": synth_email, "created_at": now}
        batch.set(lookups.document(inv_key), {**lookup_payload, "kind": "inv"})
        batch.set(lookups.document(phone_key), {**lookup_payload, "kind": "phone"})
        batch.set(lookups.document(reg_key), {**lookup_payload, "kind": "reg"})
        batch.set(
            _wedding_ref(db, wid).collection("guest_assignments").document(uid),
            {
                "guest_uid": uid,
                "reception": {"assigned": False, "tables": [], "summary": "Unassigned"},
                "marriage": {"assigned": False, "tables": [], "summary": "Unassigned"},
                "reception_status": pre_status,
                "marriage_status": "Registered",
                "updated_at": now,
            },
        )
        batch.commit()

        _log_audit(db, wid, "guest", "GUEST_REGISTERED", f"{full_name} ({attending} attending, WC={wc_count})", "both")
        custom_token = mint_custom_token(uid, claims)
        resp_guest = dict(guest_doc)
        resp_guest["qr_url"] = f"/api/qr/{reg_id}"
        resp_guest["qr_download_url"] = f"/api/qr/{reg_id}?download=1"
        return 201, {
            "role": "guest",
            "user": resp_guest,
            "wedding": safe_wedding_public(wedding),
            "custom_token": custom_token,
        }
    except Exception:
        try:
            fb_auth.delete_user(uid)
        except Exception:
            pass
        raise


def login_guest(wedding_code: str, identifier: str, password: str) -> tuple[int, dict]:
    wcode = (wedding_code or "").strip().upper()
    ident = (identifier or "").strip()
    if not wcode or not ident or not password:
        return 400, {"error": "Wedding code, Invitation ID / phone, and password are required."}

    db = get_firestore()
    code_snap = db.collection("wedding_codes").document(wcode).get()
    if not code_snap.exists:
        return 401, {"error": "Invalid wedding code or login details."}
    wid = code_snap.to_dict()["wedding_id"]

    lookups = _wedding_ref(db, wid).collection("guest_lookups")
    norm_ph = normalize_phone(ident)
    norm_id = ident.upper()
    target = None
    for key in (_lookup_doc_id("phone", norm_ph), _lookup_doc_id("inv", norm_id), _lookup_doc_id("reg", norm_id)):
        snap = lookups.document(key).get()
        if snap.exists:
            target = snap.to_dict()
            break

    if not target:
        return 401, {"error": "Invalid wedding code or login details."}

    try:
        verify_password_with_firebase(target["auth_email"], password)
    except FirebaseAuthError:
        return 401, {"error": "Invalid wedding code or login details."}

    uid = target["uid"]
    gsnap = _wedding_ref(db, wid).collection("guests").document(uid).get()
    wsnap = _wedding_ref(db, wid).get()
    if not gsnap.exists or not wsnap.exists:
        return 401, {"error": "Invalid wedding code or login details."}

    guest = _strip_private(gsnap.to_dict())
    guest["id"] = uid
    guest["uid"] = uid
    guest["qr_url"] = f"/api/qr/{guest['registration_id']}"
    guest["qr_download_url"] = f"/api/qr/{guest['registration_id']}?download=1"
    wedding = wsnap.to_dict()
    wedding["id"] = wid

    claims = {"role": "guest", "wedding_id": wid, "wedding_code": wcode, "guest_id": guest["registration_id"]}
    get_auth_client().set_custom_user_claims(uid, claims)
    custom_token = mint_custom_token(uid, claims)
    return 200, {
        "role": "guest",
        "user": guest,
        "wedding": safe_wedding_public(wedding),
        "custom_token": custom_token,
    }


# ---------- Helpers for Firestore reads ----------
def _load_tables(db, wedding_id: str, event_type: str) -> list[dict]:
    snaps = _wedding_ref(db, wedding_id).collection("tables").where("event_type", "==", event_type).stream()
    out = []
    for s in snaps:
        d = s.to_dict()
        d["id"] = s.id
        out.append(d)
    out.sort(key=lambda t: (t.get("is_emergency", False), t.get("pos_y", 0), t.get("pos_x", 0), t.get("order_index", 0), t["id"]))
    return out


def _load_guests(db, wedding_id: str) -> list[dict]:
    snaps = _wedding_ref(db, wedding_id).collection("guests").stream()
    out = []
    for s in snaps:
        d = _strip_private(s.to_dict())
        d["id"] = s.id
        d["uid"] = s.id
        out.append(d)
    return out


def _load_assignments(db, wedding_id: str, event_type: str) -> list[dict]:
    snaps = _wedding_ref(db, wedding_id).collection("seat_assignments").where("event_type", "==", event_type).stream()
    out = []
    for s in snaps:
        d = s.to_dict()
        d["id"] = s.id
        out.append(d)
    return out


def _format_guest_assignment(assignments: list[dict], tables_by_id: dict, guest_uid: str) -> dict:
    rows = [a for a in assignments if a.get("guest_uid") == guest_uid]
    if not rows:
        return {"assigned": False, "tables": [], "summary": "Unassigned"}
    rows.sort(key=lambda a: (tables_by_id.get(a["table_id"], {}).get("table_code", ""), int(a.get("seat_number", 0))))
    grouped = {}
    for r in rows:
        tid = r["table_id"]
        t = tables_by_id.get(tid, {})
        if tid not in grouped:
            grouped[tid] = {
                "table_id": tid,
                "table_code": t.get("table_code", tid),
                "label": t.get("label", ""),
                "row_group": t.get("row_group", ""),
                "condition_status": t.get("condition_status", "Available"),
                "is_emergency": bool(t.get("is_emergency", False)),
                "seat_numbers": [],
                "wheelchair_seats": [],
            }
        grouped[tid]["seat_numbers"].append(int(r["seat_number"]))
        if r.get("is_wheelchair_seat"):
            grouped[tid]["wheelchair_seats"].append(int(r["seat_number"]))
    tables = list(grouped.values())
    summary = "; ".join(
        f"{t['table_code']} (Seats {', '.join(str(x) for x in t['seat_numbers'])})"
        for t in tables
    )
    return {"assigned": True, "tables": tables, "summary": summary}


def sync_guest_assignment_views(db, wedding_id: str, target_uids: set[str] | None = None) -> None:
    """Keep per-guest summary docs synchronized so guest onSnapshot updates live with zero privacy leakage."""
    guests = _load_guests(db, wedding_id)
    r_tables = {t["id"]: t for t in _load_tables(db, wedding_id, "reception")}
    m_tables = {t["id"]: t for t in _load_tables(db, wedding_id, "marriage")}
    r_asg = _load_assignments(db, wedding_id, "reception")
    m_asg = _load_assignments(db, wedding_id, "marriage")
    now = utc_now_iso()
    col = _wedding_ref(db, wedding_id).collection("guest_assignments")
    batch = db.batch()
    count = 0
    for g in guests:
        uid = g["id"]
        if target_uids is not None and uid not in target_uids:
            continue
        batch.set(
            col.document(uid),
            {
                "guest_uid": uid,
                "reception": _format_guest_assignment(r_asg, r_tables, uid),
                "marriage": _format_guest_assignment(m_asg, m_tables, uid),
                "reception_status": g.get("reception_status", "Registered"),
                "marriage_status": g.get("marriage_status", "Registered"),
                "cancelled": bool(g.get("cancelled", False)),
                "updated_at": now,
            },
        )
        count += 1
        if count >= 400:
            batch.commit()
            batch = db.batch()
            count = 0
    if count > 0:
        batch.commit()


def compute_stats(db, wedding_id: str, event_type: str = "reception", _cache: dict | None = None) -> dict:
    status_col = "reception_status" if event_type == "reception" else "marriage_status"
    guests = (_cache.get("guests") if _cache else None)
    if guests is None:
        guests = _load_guests(db, wedding_id)
    active_guests = [g for g in guests if not g.get("cancelled")]
    total_reg = len(active_guests)
    total_expected = sum(int(g.get("attending_count", 1)) for g in active_guests)
    arrived_guests = sum(1 for g in active_guests if g.get(status_col) == "Arrived")
    arrived_heads = sum(int(g.get("attending_count", 1)) for g in active_guests if g.get(status_col) == "Arrived")
    wc_needed = sum(int(g.get("wheelchair_count", 0)) for g in active_guests if g.get("has_wheelchair"))
    additional_guests = sum(int(g.get("attending_count", 1)) for g in active_guests if g.get("is_walk_in"))
    priority_guests = sum(1 for g in active_guests if g.get("priority_seating"))

    tables = _load_tables(db, wedding_id, event_type)
    usable_normal = [t for t in tables if not t.get("is_emergency") and t.get("condition_status") in USABLE_STATUSES]
    usable_approved_em = [t for t in tables if t.get("is_emergency") and t.get("emergency_approved") and t.get("condition_status") in USABLE_STATUSES]
    reserve_em = [t for t in tables if t.get("is_emergency") and not t.get("emergency_approved") and t.get("condition_status") in USABLE_STATUSES]
    damaged_tables = [t for t in tables if t.get("condition_status") not in USABLE_STATUSES]

    total_active_cap = sum(int(t.get("capacity", 0)) for t in usable_normal + usable_approved_em)
    total_wc_cap = sum(int(t.get("wheelchair_capacity", 0)) for t in usable_normal + usable_approved_em)
    emergency_seats_avail = sum(int(t.get("capacity", 0)) for t in reserve_em)

    usable_ids = {t["id"] for t in tables if t.get("condition_status") in USABLE_STATUSES}
    asg = _load_assignments(db, wedding_id, event_type)
    occupied_seats = sum(1 for a in asg if a.get("table_id") in usable_ids)

    open_dmg = sum(
        1
        for d in _wedding_ref(db, wedding_id).collection("damage_alerts").where("event_type", "==", event_type).stream()
        if d.to_dict().get("status") == "Open"
    )
    pending_em = sum(
        1
        for r in _wedding_ref(db, wedding_id).collection("emergency_requests").where("event_type", "==", event_type).stream()
        if r.to_dict().get("status") == "Pending"
    )

    return {
        "event_type": event_type,
        "total_registered_guests": total_reg,
        "total_expected_attendees": total_expected,
        "arrived_guests": arrived_guests,
        "arrived_heads": arrived_heads,
        "not_arrived_guests": max(0, total_reg - arrived_guests),
        "occupied_seats": occupied_seats,
        "available_seats": max(0, total_active_cap - occupied_seats),
        "active_capacity": total_active_cap,
        "wheelchair_required": wc_needed,
        "wheelchair_capacity": total_wc_cap,
        "emergency_seats_available": emergency_seats_avail,
        "additional_guests": additional_guests,
        "priority_guests": priority_guests,
        "overflow_seats": max(0, total_expected - total_active_cap),
        "damaged_tables_count": len(damaged_tables),
        "open_damage_alerts": open_dmg,
        "pending_emergencies": pending_em,
    }


def _table_slots(table: dict, used_seats: set[int], used_wc: int) -> dict:
    total_cap = int(table.get("capacity", 0))
    wc_cap = int(table.get("wheelchair_capacity", 0))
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


def _rank_tables(tables_with_slots: list[dict], guest: dict, prefer_table_id: str | None = None) -> list[dict]:
    wants_priority = bool(guest.get("priority_seating"))
    needs_wc = int(guest.get("wheelchair_count", 0)) if guest.get("has_wheelchair") else 0
    needs_reg = max(0, int(guest.get("attending_count", 1)) - needs_wc)
    party_size = int(guest.get("attending_count", 1))
    scored = []
    for item in tables_with_slots:
        t = item["table"]
        s = item["slots"]
        score = 0.0
        if s["wc_free"] >= needs_wc and s["regular_free"] >= needs_reg:
            score += 200.0
        if wants_priority and t.get("is_priority_zone"):
            score += 120.0
        elif not wants_priority and t.get("is_priority_zone"):
            score -= 35.0
        if needs_wc > 0 and s["wc_free"] >= needs_wc:
            score += 150.0
        elif needs_wc > 0 and s["wc_free"] > 0:
            score += 40.0
        if not t.get("is_emergency"):
            score += 60.0
        if prefer_table_id and t["id"] == prefer_table_id:
            score += 140.0
        if s["total_free"] >= party_size:
            waste = s["total_free"] - party_size
            score += max(0.0, 20.0 - waste * 1.5)
        score += max(0.0, 10.0 - int(t.get("order_index", 0)) * 0.05)
        scored.append((score, item))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [x[1] for x in scored]


def _sync_table_statuses(db, wedding_id: str, event_type: str, tables: list[dict], assignments: list[dict], now: str) -> None:
    counts = {}
    for a in assignments:
        tid = a["table_id"]
        counts[tid] = counts.get(tid, 0) + 1
    col = _wedding_ref(db, wedding_id).collection("tables")
    batch = db.batch()
    dirty = 0
    for t in tables:
        if t.get("condition_status") not in USABLE_STATUSES:
            continue
        new_status = "Occupied" if counts.get(t["id"], 0) > 0 else "Available"
        if new_status != t.get("condition_status"):
            batch.update(col.document(t["id"]), {"condition_status": new_status, "updated_at": now})
            t["condition_status"] = new_status
            dirty += 1
    if dirty > 0:
        batch.commit()


def run_ai_seating_allocation(wedding_id: str, event_type: str = "reception", preserve_existing: bool = True) -> dict:
    db = get_firestore()
    now = utc_now_iso()
    asg_col = _wedding_ref(db, wedding_id).collection("seat_assignments")

    existing_asg = _load_assignments(db, wedding_id, event_type)
    if not preserve_existing and existing_asg:
        batch = db.batch()
        for idx, a in enumerate(existing_asg, 1):
            batch.delete(asg_col.document(a["id"]))
            if idx % 400 == 0:
                batch.commit()
                batch = db.batch()
        batch.commit()
        existing_asg = []

    all_tables = _load_tables(db, wedding_id, event_type)
    usable = [
        t for t in all_tables
        if t.get("condition_status") in USABLE_STATUSES and (not t.get("is_emergency") or t.get("emergency_approved"))
    ]
    tables_with_slots = []
    for t in usable:
        t_rows = [a for a in existing_asg if a["table_id"] == t["id"]]
        used_seats = {int(a["seat_number"]) for a in t_rows}
        used_wc = sum(1 for a in t_rows if a.get("is_wheelchair_seat"))
        tables_with_slots.append({"table": t, "slots": _table_slots(t, used_seats, used_wc)})

    guests = [g for g in _load_guests(db, wedding_id) if not g.get("cancelled")]
    guests.sort(
        key=lambda g: (
            -(int(bool(g.get("has_wheelchair"))) * 2 + int(bool(g.get("priority_seating")))),
            -int(bool(g.get("has_wheelchair"))),
            -int(bool(g.get("priority_seating"))),
            -int(g.get("attending_count", 1)),
            g.get("created_at", ""),
        )
    )
    guests_by_id = {g["id"]: g for g in guests}

    existing_counts = {}
    existing_group_table = {}
    for a in existing_asg:
        gid = a["guest_uid"]
        wc_c, reg_c = existing_counts.get(gid, (0, 0))
        if a.get("is_wheelchair_seat"):
            wc_c += 1
        else:
            reg_c += 1
        existing_counts[gid] = (wc_c, reg_c)
        grp = (guests_by_id.get(gid, {}).get("group_name") or "").lower()
        if grp:
            existing_group_table[grp] = a["table_id"]

    new_docs = []
    assigned_guests = 0
    assigned_seats = 0
    overflow_seats = 0
    conflicts = []

    def _assign(guest, item, max_wc, max_reg, note):
        t = item["table"]
        s = item["slots"]
        put_wc = min(max_wc, s["wc_free"])
        put_reg = min(max_reg, s["regular_free"])
        put_total = put_wc + put_reg
        if put_total <= 0 or not s["free_seat_nums"]:
            return 0, 0
        seats = s["free_seat_nums"][:put_total]
        wc_rem = put_wc
        for sn in seats:
            is_wc = wc_rem > 0
            if is_wc:
                wc_rem -= 1
            doc_id = _assignment_doc_id(event_type, t["id"], sn)
            doc = {
                "id": doc_id,
                "wedding_id": wedding_id,
                "event_type": event_type,
                "table_id": t["id"],
                "table_code": t["table_code"],
                "guest_uid": guest["id"],
                "guest_name": guest.get("full_name", ""),
                "registration_id": guest.get("registration_id", ""),
                "seat_number": int(sn),
                "is_wheelchair_seat": is_wc,
                "is_priority_seat": bool(guest.get("priority_seating")),
                "assigned_by": "AI",
                "note": note,
                "created_at": now,
            }
            new_docs.append(doc)
        used = set(seats)
        s["free_seat_nums"] = [sn for sn in s["free_seat_nums"] if sn not in used]
        s["wc_free"] -= put_wc
        s["regular_free"] -= put_reg
        s["total_free"] = len(s["free_seat_nums"])
        return put_wc, put_reg

    for g in guests:
        need_wc_total = int(g.get("wheelchair_count", 0)) if g.get("has_wheelchair") else 0
        need_reg_total = max(0, int(g.get("attending_count", 1)) - need_wc_total)
        have_wc, have_reg = existing_counts.get(g["id"], (0, 0))
        rem_wc = max(0, need_wc_total - have_wc)
        rem_reg = max(0, need_reg_total - have_reg)
        if rem_wc == 0 and rem_reg == 0:
            continue
        prefer_tid = existing_group_table.get((g.get("group_name") or "").lower())
        ranked = _rank_tables(tables_with_slots, g, prefer_table_id=prefer_tid)
        placed_together = False
        for item in ranked:
            if item["slots"]["wc_free"] >= rem_wc and item["slots"]["regular_free"] >= rem_reg:
                pw, pr = _assign(g, item, rem_wc, rem_reg, "Priority/Accessible optimal fit" if (g.get("priority_seating") or rem_wc > 0) else "Smart AI allocation")
                rem_wc -= pw
                rem_reg -= pr
                assigned_seats += pw + pr
                placed_together = True
                if g.get("group_name"):
                    existing_group_table[g["group_name"].lower()] = item["table"]["id"]
                break
        if not placed_together:
            for item in ranked:
                if rem_wc == 0 and rem_reg == 0:
                    break
                if (rem_wc > 0 and item["slots"]["wc_free"] > 0) or (rem_reg > 0 and item["slots"]["regular_free"] > 0):
                    pw, pr = _assign(g, item, rem_wc, rem_reg, "Split across nearby table")
                    rem_wc -= pw
                    rem_reg -= pr
                    assigned_seats += pw + pr
                    if g.get("group_name") and g["group_name"].lower() not in existing_group_table:
                        existing_group_table[g["group_name"].lower()] = item["table"]["id"]
        if rem_wc == 0 and rem_reg == 0:
            assigned_guests += 1
        else:
            overflow_seats += rem_wc + rem_reg
            conflicts.append(
                {
                    "guest_id": g["id"],
                    "guest_name": g.get("full_name", ""),
                    "missing_regular_seats": rem_reg,
                    "missing_wheelchair_spaces": rem_wc,
                    "reason": "Insufficient wheelchair-accessible spaces available." if rem_wc > 0 else "Venue normal seating capacity reached — approve emergency tables.",
                }
            )

    if new_docs:
        batch = db.batch()
        for idx, doc in enumerate(new_docs, 1):
            batch.set(asg_col.document(doc["id"]), doc)
            if idx % 400 == 0:
                batch.commit()
                batch = db.batch()
        batch.commit()

    all_asg_after = existing_asg + new_docs
    _sync_table_statuses(db, wedding_id, event_type, all_tables, all_asg_after, now)

    suggested_emergencies = []
    if overflow_seats > 0:
        em_col = _wedding_ref(db, wedding_id).collection("emergency_requests")
        existing_pending = {
            r.to_dict().get("table_id")
            for r in em_col.where("event_type", "==", event_type).stream()
            if r.to_dict().get("status") == "Pending"
        }
        needed = overflow_seats
        for em in [t for t in all_tables if t.get("is_emergency") and not t.get("emergency_approved") and t.get("condition_status") in USABLE_STATUSES]:
            if needed <= 0:
                break
            if em["id"] not in existing_pending:
                em_col.add(
                    {
                        "wedding_id": wedding_id,
                        "event_type": event_type,
                        "table_id": em["id"],
                        "table_code": em["table_code"],
                        "label": em.get("label", ""),
                        "capacity": int(em.get("capacity", 0)),
                        "requested_reason": f"Overflow detected: {overflow_seats} additional seat(s) required beyond active capacity.",
                        "extra_guests_detected": overflow_seats,
                        "status": "Pending",
                        "created_at": now,
                        "resolved_at": None,
                    }
                )
            suggested_emergencies.append({"table_id": em["id"], "table_code": em["table_code"], "capacity": int(em.get("capacity", 0))})
            needed -= int(em.get("capacity", 0))

    sync_guest_assignment_views(db, wedding_id)
    _log_audit(db, wedding_id, "organiser", "AI_SEATING_RUN", f"Allocated {assigned_seats} seat(s) for {assigned_guests} guest group(s); overflow={overflow_seats}", event_type)
    return {
        "event_type": event_type,
        "assigned_guests": assigned_guests,
        "assigned_seats": assigned_seats,
        "overflow_seats": overflow_seats,
        "conflicts": conflicts,
        "suggested_emergencies": suggested_emergencies,
        "stats": compute_stats(db, wedding_id, event_type),
    }


def validate_and_move_guest(wedding_id: str, event_type: str, guest_uid: str, target_table_id: str) -> tuple[int, dict]:
    db = get_firestore()
    gsnap = _wedding_ref(db, wedding_id).collection("guests").document(guest_uid).get()
    if not gsnap.exists or gsnap.to_dict().get("cancelled"):
        return 404, {"error": "Guest not found."}
    guest = _strip_private(gsnap.to_dict())
    guest["id"] = guest_uid

    tsnap = _wedding_ref(db, wedding_id).collection("tables").document(target_table_id).get()
    if not tsnap.exists or tsnap.to_dict().get("event_type") != event_type:
        return 404, {"error": "Target table not found."}
    table = tsnap.to_dict()
    table["id"] = target_table_id

    if table.get("condition_status") not in USABLE_STATUSES:
        return 409, {"error": f"Cannot assign to {table['table_code']} because it is {table['condition_status']}."}
    if table.get("is_emergency") and not table.get("emergency_approved"):
        return 409, {"error": f"{table['table_code']} is an unapproved emergency table. Approve it first."}

    all_asg = _load_assignments(db, wedding_id, event_type)
    other_rows = [a for a in all_asg if a["table_id"] == target_table_id and a["guest_uid"] != guest_uid]
    used_seats = {int(a["seat_number"]) for a in other_rows}
    used_wc = sum(1 for a in other_rows if a.get("is_wheelchair_seat"))
    slots = _table_slots(table, used_seats, used_wc)

    need_wc = int(guest.get("wheelchair_count", 0)) if guest.get("has_wheelchair") else 0
    need_reg = max(0, int(guest.get("attending_count", 1)) - need_wc)

    if slots["total_free"] < need_wc + need_reg:
        return 409, {"error": f"{table['table_code']} only has {slots['total_free']} free seat(s) for a party of {need_wc + need_reg}."}
    if need_wc > slots["wc_free"]:
        return 409, {"error": f"{table['table_code']} only has {slots['wc_free']} available wheelchair space(s); guest needs {need_wc}."}
    if need_reg > slots["regular_free"]:
        return 409, {"error": f"{table['table_code']} only has {slots['regular_free']} regular seat(s) available (wheelchair spaces are strictly reserved)."}

    now = utc_now_iso()
    asg_col = _wedding_ref(db, wedding_id).collection("seat_assignments")
    batch = db.batch()
    for a in all_asg:
        if a["guest_uid"] == guest_uid:
            batch.delete(asg_col.document(a["id"]))

    seats = slots["free_seat_nums"][: need_wc + need_reg]
    wc_left = need_wc
    new_rows = []
    for sn in seats:
        is_wc = wc_left > 0
        if is_wc:
            wc_left -= 1
        doc_id = _assignment_doc_id(event_type, target_table_id, sn)
        doc = {
            "id": doc_id,
            "wedding_id": wedding_id,
            "event_type": event_type,
            "table_id": target_table_id,
            "table_code": table["table_code"],
            "guest_uid": guest_uid,
            "guest_name": guest.get("full_name", ""),
            "registration_id": guest.get("registration_id", ""),
            "seat_number": int(sn),
            "is_wheelchair_seat": is_wc,
            "is_priority_seat": bool(guest.get("priority_seating")),
            "assigned_by": "Manual",
            "note": "Organiser validated move",
            "created_at": now,
        }
        batch.set(asg_col.document(doc_id), doc)
        new_rows.append(doc)
    batch.commit()

    all_tables = _load_tables(db, wedding_id, event_type)
    kept_asg = [a for a in all_asg if a["guest_uid"] != guest_uid] + new_rows
    _sync_table_statuses(db, wedding_id, event_type, all_tables, kept_asg, now)
    sync_guest_assignment_views(db, wedding_id, {guest_uid})
    _log_audit(db, wedding_id, "organiser", "MANUAL_MOVE", f"Moved {guest['full_name']} to {table['table_code']} (Seats {seats})", event_type)
    return 200, {"ok": True, "table_code": table["table_code"], "seats": seats}


# ---------- Dashboard / Queries ----------
def get_overview(wedding_id: str, event_type: str = "reception") -> dict:
    db = get_firestore()
    wsnap = _wedding_ref(db, wedding_id).get()
    w = wsnap.to_dict() if wsnap.exists else {}
    w["id"] = wedding_id
    guests = _load_guests(db, wedding_id)
    stats_r = compute_stats(db, wedding_id, "reception", {"guests": guests})
    stats_m = compute_stats(db, wedding_id, "marriage", {"guests": guests})
    audits = [
        a.to_dict()
        for a in _wedding_ref(db, wedding_id).collection("audit_logs").order_by("created_at", direction=gcf.Query.DESCENDING).limit(12).stream()
    ]
    anns = []
    for s in _wedding_ref(db, wedding_id).collection("announcements").order_by("created_at", direction=gcf.Query.DESCENDING).limit(10).stream():
        d = s.to_dict()
        d["id"] = s.id
        anns.append(d)
    return {
        "wedding": w,
        "stats": stats_r if event_type == "reception" else stats_m,
        "reception_stats": stats_r,
        "marriage_stats": stats_m,
        "audit": audits,
        "announcements": anns,
    }


def list_guests(wedding_id: str, search: str = "", wc_filter: str = "All", prio_filter: str = "All", att_filter: str = "All", event_type: str = "reception", sort_by: str = "created_at") -> dict:
    db = get_firestore()
    guests = _load_guests(db, wedding_id)
    r_tables = {t["id"]: t for t in _load_tables(db, wedding_id, "reception")}
    m_tables = {t["id"]: t for t in _load_tables(db, wedding_id, "marriage")}
    r_asg = _load_assignments(db, wedding_id, "reception")
    m_asg = _load_assignments(db, wedding_id, "marriage")

    out = []
    q = (search or "").strip().lower()
    for g in guests:
        status_val = "Cancelled" if g.get("cancelled") else (g.get("reception_status") if event_type == "reception" else g.get("marriage_status"))
        if wc_filter == "Yes" and not g.get("has_wheelchair"):
            continue
        if wc_filter == "No" and g.get("has_wheelchair"):
            continue
        if prio_filter == "Yes" and not g.get("priority_seating"):
            continue
        if prio_filter == "No" and g.get("priority_seating"):
            continue
        if att_filter != "All" and status_val != att_filter:
            continue
        if q:
            hay = f"{g.get('full_name','')} {g.get('invitation_id','')} {g.get('registration_id','')} {g.get('phone','')} {g.get('group_name','')}".lower()
            if q not in hay:
                continue
        g["attendance_status"] = status_val
        g["reception_assignment"] = _format_guest_assignment(r_asg, r_tables, g["id"])
        g["marriage_assignment"] = _format_guest_assignment(m_asg, m_tables, g["id"])
        out.append(g)

    if sort_by == "name":
        out.sort(key=lambda x: x.get("full_name", "").lower())
    elif sort_by == "attending":
        out.sort(key=lambda x: -int(x.get("attending_count", 1)))
    elif sort_by == "priority":
        out.sort(key=lambda x: (not x.get("priority_seating"), x.get("full_name", "").lower()))
    elif sort_by == "wheelchair":
        out.sort(key=lambda x: (not x.get("has_wheelchair"), x.get("full_name", "").lower()))
    else:
        out.sort(key=lambda x: x.get("created_at", ""), reverse=True)

    return {"guests": out, "stats": compute_stats(db, wedding_id, event_type, {"guests": guests})}


def get_seating_map(wedding_id: str, event_type: str = "reception") -> dict:
    db = get_firestore()
    tables = _load_tables(db, wedding_id, event_type)
    guests = _load_guests(db, wedding_id)
    guests_by_id = {g["id"]: g for g in guests}
    asg = _load_assignments(db, wedding_id, event_type)

    assigned_uids = set()
    by_table = {}
    for a in asg:
        by_table.setdefault(a["table_id"], []).append(a)
        assigned_uids.add(a["guest_uid"])

    out_tables = []
    for t in tables:
        rows = sorted(by_table.get(t["id"], []), key=lambda x: int(x["seat_number"]))
        seats_by_num = {}
        for r in rows:
            g = guests_by_id.get(r["guest_uid"], {})
            status_key = "reception_status" if event_type == "reception" else "marriage_status"
            seats_by_num[int(r["seat_number"])] = {
                "seat_number": int(r["seat_number"]),
                "status": "Wheelchair" if r.get("is_wheelchair_seat") else ("Priority" if r.get("is_priority_seat") else "Occupied"),
                "is_wheelchair_seat": bool(r.get("is_wheelchair_seat")),
                "is_priority_seat": bool(r.get("is_priority_seat")),
                "guest_id": r["guest_uid"],
                "guest_name": g.get("full_name", r.get("guest_name", "")),
                "registration_id": g.get("registration_id", r.get("registration_id", "")),
                "group_name": g.get("group_name", ""),
                "arrived": g.get(status_key) == "Arrived",
            }
        used_wc = sum(1 for r in rows if r.get("is_wheelchair_seat"))
        wc_left = max(0, int(t.get("wheelchair_capacity", 0)) - used_wc)
        seat_list = []
        for sn in range(1, int(t.get("capacity", 0)) + 1):
            if sn in seats_by_num:
                seat_list.append(seats_by_num[sn])
            elif t.get("condition_status") not in USABLE_STATUSES:
                seat_list.append({"seat_number": sn, "status": "Unavailable", "guest_id": None})
            elif wc_left > 0:
                wc_left -= 1
                seat_list.append({"seat_number": sn, "status": "WheelchairReserved", "guest_id": None})
            elif t.get("is_priority_zone"):
                seat_list.append({"seat_number": sn, "status": "PriorityAvailable", "guest_id": None})
            else:
                seat_list.append({"seat_number": sn, "status": "Available", "guest_id": None})
        occupied = len(rows)
        out_tables.append(
            {
                **t,
                "occupied_count": occupied,
                "free_count": max(0, int(t.get("capacity", 0)) - occupied),
                "seats": seat_list,
            }
        )

    unassigned = [
        {
            "id": g["id"],
            "full_name": g.get("full_name", ""),
            "registration_id": g.get("registration_id", ""),
            "attending_count": int(g.get("attending_count", 1)),
            "has_wheelchair": bool(g.get("has_wheelchair")),
            "wheelchair_count": int(g.get("wheelchair_count", 0)),
            "priority_seating": bool(g.get("priority_seating")),
            "group_name": g.get("group_name", ""),
        }
        for g in guests
        if not g.get("cancelled") and g["id"] not in assigned_uids
    ]
    unassigned.sort(key=lambda g: (not g["priority_seating"], not g["has_wheelchair"], g["full_name"].lower()))
    return {
        "event_type": event_type,
        "tables": out_tables,
        "unassigned_guests": unassigned,
        "stats": compute_stats(db, wedding_id, event_type, {"guests": guests}),
    }


def get_guest_dashboard(wedding_id: str, guest_uid: str) -> tuple[int, dict]:
    db = get_firestore()
    gsnap = _wedding_ref(db, wedding_id).collection("guests").document(guest_uid).get()
    wsnap = _wedding_ref(db, wedding_id).get()
    if not gsnap.exists or not wsnap.exists:
        return 404, {"error": "Guest profile not found."}
    g = _strip_private(gsnap.to_dict())
    g["id"] = guest_uid
    g["uid"] = guest_uid
    g["qr_url"] = f"/api/qr/{g['registration_id']}"
    g["qr_download_url"] = f"/api/qr/{g['registration_id']}?download=1"
    w = wsnap.to_dict()
    w["id"] = wedding_id

    ga_snap = _wedding_ref(db, wedding_id).collection("guest_assignments").document(guest_uid).get()
    if ga_snap.exists:
        ga = ga_snap.to_dict()
        r_asg = ga.get("reception", {"assigned": False, "tables": [], "summary": "Unassigned"})
        m_asg = ga.get("marriage", {"assigned": False, "tables": [], "summary": "Unassigned"})
    else:
        r_tables = {t["id"]: t for t in _load_tables(db, wedding_id, "reception")}
        m_tables = {t["id"]: t for t in _load_tables(db, wedding_id, "marriage")}
        r_asg = _format_guest_assignment(_load_assignments(db, wedding_id, "reception"), r_tables, guest_uid)
        m_asg = _format_guest_assignment(_load_assignments(db, wedding_id, "marriage"), m_tables, guest_uid)

    gifts = []
    for s in _wedding_ref(db, wedding_id).collection("gifts").order_by("created_at", direction=gcf.Query.DESCENDING).stream():
        d = s.to_dict()
        d["id"] = s.id
        gifts.append(d)
    anns = []
    for s in _wedding_ref(db, wedding_id).collection("announcements").order_by("created_at", direction=gcf.Query.DESCENDING).limit(6).stream():
        d = s.to_dict()
        d["id"] = s.id
        anns.append(d)

    return 200, {
        "guest": g,
        "wedding": safe_wedding_public(w),
        "reception_assignment": r_asg,
        "marriage_assignment": m_asg,
        "gifts": gifts,
        "announcements": anns,
    }


def search_checkin(wedding_id: str, q: str, event_type: str = "reception") -> dict:
    term = (q or "").strip().lower()
    if len(term) < 2:
        return {"results": []}
    db = get_firestore()
    guests = _load_guests(db, wedding_id)
    tables = {t["id"]: t for t in _load_tables(db, wedding_id, event_type)}
    asg = _load_assignments(db, wedding_id, event_type)
    results = []
    for g in guests:
        hay = f"{g.get('full_name','')} {g.get('invitation_id','')} {g.get('registration_id','')} {g.get('phone','')}".lower()
        if term in hay:
            g["assignment"] = _format_guest_assignment(asg, tables, g["id"])
            results.append(g)
    results.sort(key=lambda x: x.get("full_name", "").lower())
    return {"results": results[:20]}


def checkin_guest(wedding_id: str, raw_code: str, event_type: str = "reception") -> tuple[int, dict]:
    if not raw_code:
        return 400, {"error": "Please scan a QR code or select a guest."}
    parts = raw_code.split("|")
    lookup_reg = parts[1].strip() if len(parts) >= 3 and parts[0] == "WW" else raw_code
    lookup_tok = parts[2].strip() if len(parts) >= 3 and parts[0] == "WW" else ""

    db = get_firestore()
    guests = _load_guests(db, wedding_id)
    found = None
    for g in guests:
        if lookup_tok:
            if g.get("registration_id") == lookup_reg and g.get("qr_token") == lookup_tok:
                found = g
                break
        else:
            up = lookup_reg.upper()
            if (
                g.get("registration_id", "").upper() == up
                or g.get("invitation_id", "").upper() == up
                or g.get("qr_token", "").upper() == up
            ):
                found = g
                break
    if not found:
        return 404, {"error": "Invalid QR code or registration ID for this wedding."}
    if found.get("cancelled"):
        return 409, {"error": f"{found.get('full_name')}'s registration is marked as Cancelled."}

    status_col = "reception_status" if event_type == "reception" else "marriage_status"
    ts_col = "reception_checked_in_at" if event_type == "reception" else "marriage_checked_in_at"
    tables = {t["id"]: t for t in _load_tables(db, wedding_id, event_type)}
    asg = _format_guest_assignment(_load_assignments(db, wedding_id, event_type), tables, found["id"])

    guest_ref = _wedding_ref(db, wedding_id).collection("guests").document(found["id"])
    now = utc_now_iso()

    @gcf.transactional
    def _mark_arrived(tx):
        snap = guest_ref.get(transaction=tx)
        cur = snap.to_dict() or {}
        if cur.get(status_col) == "Arrived":
            return False, cur.get(ts_col) or "earlier"
        tx.update(guest_ref, {status_col: "Arrived", ts_col: now, "updated_at": now})
        return True, now

    tx = db.transaction()
    ok, ts_val = _mark_arrived(tx)
    if not ok:
        return 409, {
            "error": f"{found['full_name']} already checked in at {ts_val}. Duplicate check-in prevented.",
            "already_checked_in": True,
            "guest_name": found["full_name"],
            "assignment": asg,
        }

    found[status_col] = "Arrived"
    found[ts_col] = now
    sync_guest_assignment_views(db, wedding_id, {found["id"]})
    _log_audit(db, wedding_id, "organiser", "GUEST_CHECKED_IN", f"{found['full_name']} ({found['registration_id']}) arrived — {asg['summary']}", event_type)
    return 200, {"ok": True, "guest": found, "assignment": asg}


def add_walk_in(wedding_id: str, body: dict) -> tuple[int, dict]:
    full_name = (body.get("full_name") or "").strip()
    phone = normalize_phone(body.get("phone") or "9000000000")
    ev_type = (body.get("event_type") or "reception").lower()
    if ev_type not in EVENT_TYPES:
        ev_type = "reception"
    try:
        attending = max(1, min(20, int(body.get("attending_count") or 1)))
    except (TypeError, ValueError):
        return 400, {"error": "Invalid attendee count."}
    has_wc = bool(body.get("has_wheelchair", False))
    wc_count = max(0, min(attending, int(body.get("wheelchair_count") or (1 if has_wc else 0)))) if has_wc else 0
    if len(full_name) < 2:
        return 400, {"error": "Walk-in guest name is required."}

    db = get_firestore()
    reg_id = _generate_unique_reg_id(db, wedding_id)
    inv_id = f"WALK-{secrets.token_hex(3).upper()}"
    uid = f"walkin_{secrets.token_hex(8)}"
    now = utc_now_iso()
    guest_doc = {
        "id": uid,
        "uid": uid,
        "wedding_id": wedding_id,
        "registration_id": reg_id,
        "qr_token": generate_qr_token(),
        "invitation_id": inv_id,
        "full_name": full_name,
        "phone": phone,
        "attending_count": attending,
        "family_count": max(0, attending - 1),
        "group_name": "Walk-in Guests",
        "family_seating_pref": "",
        "has_wheelchair": has_wc,
        "wheelchair_count": wc_count,
        "assistance_count": 0,
        "accessible_guest_names": "",
        "accessibility_notes": "",
        "food_preference": "Vegetarian",
        "priority_seating": False,
        "is_walk_in": True,
        "cancelled": False,
        "reception_status": "Arrived" if ev_type == "reception" else "Registered",
        "reception_checked_in_at": now if ev_type == "reception" else None,
        "marriage_status": "Arrived" if ev_type == "marriage" else "Registered",
        "marriage_checked_in_at": now if ev_type == "marriage" else None,
        "created_at": now,
        "updated_at": now,
    }
    _wedding_ref(db, wedding_id).collection("guests").document(uid).set(guest_doc)
    _wedding_ref(db, wedding_id).collection("guest_lookups").document(_lookup_doc_id("reg", reg_id.upper())).set({"uid": uid, "kind": "reg", "created_at": now})
    alloc = run_ai_seating_allocation(wedding_id, ev_type, preserve_existing=True)
    _log_audit(db, wedding_id, "organiser", "WALK_IN_ADDED", f"Added walk-in {full_name} ({attending} guests); overflow={alloc['overflow_seats']}", ev_type)
    return 201, {"ok": True, "registration_id": reg_id, "allocation": alloc, "stats": alloc["stats"]}


# ---------- Emergencies & Table Damage ----------
def get_emergencies(wedding_id: str, event_type: str = "reception") -> dict:
    db = get_firestore()
    reqs = []
    for s in _wedding_ref(db, wedding_id).collection("emergency_requests").where("event_type", "==", event_type).stream():
        d = s.to_dict()
        d["id"] = s.id
        reqs.append(d)
    reqs.sort(key=lambda r: (0 if r.get("status") == "Pending" else 1, r.get("created_at", "")))
    em_tables = [t for t in _load_tables(db, wedding_id, event_type) if t.get("is_emergency")]
    return {
        "event_type": event_type,
        "stats": compute_stats(db, wedding_id, event_type),
        "requests": reqs,
        "emergency_tables": em_tables,
    }


def decide_emergency(wedding_id: str, body: dict, decision: str) -> tuple[int, dict]:
    req_id = body.get("request_id")
    table_id = body.get("table_id")
    ev_type = (body.get("event_type") or "reception").lower()
    db = get_firestore()
    now = utc_now_iso()

    if req_id:
        rref = _wedding_ref(db, wedding_id).collection("emergency_requests").document(str(req_id))
        rsnap = rref.get()
        if not rsnap.exists:
            return 404, {"error": "Emergency request not found."}
        rdata = rsnap.to_dict()
        table_id = rdata["table_id"]
        ev_type = rdata["event_type"]
        rref.update({"status": decision, "resolved_at": now})

    if not table_id:
        return 400, {"error": "Target emergency table is required."}
    tref = _wedding_ref(db, wedding_id).collection("tables").document(str(table_id))
    tsnap = tref.get()
    if not tsnap.exists or not tsnap.to_dict().get("is_emergency"):
        return 404, {"error": "Emergency table not found."}
    t = tsnap.to_dict()

    if decision == "Approved":
        tref.update({"emergency_approved": True, "condition_note": "Approved emergency table", "updated_at": now})
        alloc = run_ai_seating_allocation(wedding_id, ev_type, preserve_existing=True)
        _log_audit(db, wedding_id, "organiser", "EMERGENCY_APPROVED", f"Approved {t['table_code']}; seated {alloc['assigned_seats']} overflow seat(s)", ev_type)
        return 200, {"ok": True, "decision": decision, "allocation": alloc}

    tref.update({"emergency_approved": False, "condition_note": "Emergency table rejected by organiser", "updated_at": now})
    _log_audit(db, wedding_id, "organiser", "EMERGENCY_REJECTED", f"Rejected {t['table_code']}", ev_type)
    return 200, {"ok": True, "decision": decision}


def _build_damage_plan(db, wedding_id: str, event_type: str, damaged_table_id: str) -> list[dict]:
    all_asg = _load_assignments(db, wedding_id, event_type)
    affected = [a for a in all_asg if a["table_id"] == damaged_table_id]
    if not affected:
        return []
    affected.sort(key=lambda a: (not a.get("is_wheelchair_seat"), not a.get("is_priority_seat"), a.get("guest_uid", "")))
    tables = [
        t for t in _load_tables(db, wedding_id, event_type)
        if t["id"] != damaged_table_id and t.get("condition_status") in USABLE_STATUSES and (not t.get("is_emergency") or t.get("emergency_approved"))
    ]
    with_slots = []
    for t in tables:
        rows = [a for a in all_asg if a["table_id"] == t["id"]]
        used_seats = {int(a["seat_number"]) for a in rows}
        used_wc = sum(1 for a in rows if a.get("is_wheelchair_seat"))
        with_slots.append({"table": t, "slots": _table_slots(t, used_seats, used_wc)})

    plan = []
    for a in affected:
        needs_wc = bool(a.get("is_wheelchair_seat"))
        chosen = None
        for item in with_slots:
            if needs_wc and item["slots"]["wc_free"] > 0 and item["slots"]["free_seat_nums"]:
                chosen = item
                break
            if not needs_wc and item["slots"]["regular_free"] > 0 and item["slots"]["free_seat_nums"]:
                chosen = item
                break
        if chosen:
            sn = chosen["slots"]["free_seat_nums"].pop(0)
            if needs_wc:
                chosen["slots"]["wc_free"] -= 1
            else:
                chosen["slots"]["regular_free"] -= 1
            chosen["slots"]["total_free"] = len(chosen["slots"]["free_seat_nums"])
            plan.append(
                {
                    "assignment_id": a["id"],
                    "guest_uid": a["guest_uid"],
                    "guest_name": a.get("guest_name", ""),
                    "is_wheelchair_seat": needs_wc,
                    "from_table_id": damaged_table_id,
                    "from_seat": int(a["seat_number"]),
                    "to_table_id": chosen["table"]["id"],
                    "to_table_code": chosen["table"]["table_code"],
                    "to_seat": int(sn),
                    "validated": True,
                }
            )
        else:
            plan.append(
                {
                    "assignment_id": a["id"],
                    "guest_uid": a["guest_uid"],
                    "guest_name": a.get("guest_name", ""),
                    "is_wheelchair_seat": needs_wc,
                    "from_table_id": damaged_table_id,
                    "from_seat": int(a["seat_number"]),
                    "to_table_id": None,
                    "to_table_code": "No vacant compatible seat — approve emergency table",
                    "to_seat": None,
                    "validated": False,
                }
            )
    return plan


def get_damage_alerts(wedding_id: str, event_type: str = "reception") -> dict:
    db = get_firestore()
    alerts = []
    for s in _wedding_ref(db, wedding_id).collection("damage_alerts").where("event_type", "==", event_type).stream():
        d = s.to_dict()
        d["id"] = s.id
        alerts.append(d)
    alerts.sort(key=lambda a: (0 if a.get("status") == "Open" else 1, a.get("created_at", "")))
    tables = _load_tables(db, wedding_id, event_type)
    return {"event_type": event_type, "alerts": alerts, "tables": tables}


def set_table_condition(wedding_id: str, table_id: str, cond: str, note: str = "") -> tuple[int, dict]:
    if cond not in CONDITIONS:
        return 400, {"error": "Invalid table condition."}
    db = get_firestore()
    tref = _wedding_ref(db, wedding_id).collection("tables").document(str(table_id))
    tsnap = tref.get()
    if not tsnap.exists:
        return 404, {"error": "Table not found."}
    t = tsnap.to_dict()
    now = utc_now_iso()
    tref.update({"condition_status": cond, "condition_note": (note or "")[:300], "updated_at": now})
    alert_created = None
    if cond not in USABLE_STATUSES:
        plan = _build_damage_plan(db, wedding_id, t["event_type"], table_id)
        affected = len({p["guest_uid"] for p in plan})
        _, aref = _wedding_ref(db, wedding_id).collection("damage_alerts").add(
            {
                "wedding_id": wedding_id,
                "event_type": t["event_type"],
                "table_id": table_id,
                "table_code": t["table_code"],
                "label": t.get("label", ""),
                "condition_status": cond,
                "capacity": int(t.get("capacity", 0)),
                "severity": "High",
                "affected_guests_count": affected,
                "issue_note": note or f"Table marked as {cond}",
                "proposed_plan": plan,
                "status": "Open",
                "created_at": now,
                "resolved_at": None,
            }
        )
        alert_created = {"id": aref.id, "affected_guests_count": affected, "proposed_plan": plan}
        _log_audit(db, wedding_id, "organiser", "TABLE_DAMAGE_ALERT", f"{t['table_code']} marked {cond} — {affected} guest group(s) awaiting approved reassignment", t["event_type"])
    else:
        _log_audit(db, wedding_id, "organiser", "TABLE_CONDITION_UPDATED", f"{t['table_code']} -> {cond}", t["event_type"])
    return 200, {"ok": True, "condition_status": cond, "alert": alert_created}


def approve_damage_plan(wedding_id: str, alert_id: str) -> tuple[int, dict]:
    db = get_firestore()
    aref = _wedding_ref(db, wedding_id).collection("damage_alerts").document(str(alert_id))
    asnap = aref.get()
    if not asnap.exists or asnap.to_dict().get("status") != "Open":
        return 404, {"error": "Open damage alert not found."}
    al = asnap.to_dict()
    ev_type = al["event_type"]
    plan = _build_damage_plan(db, wedding_id, ev_type, al["table_id"])
    if any(not p["validated"] for p in plan):
        return 409, {"error": "Not enough compatible vacant seats for all affected guests. Please approve an emergency table first."}

    now = utc_now_iso()
    asg_col = _wedding_ref(db, wedding_id).collection("seat_assignments")
    batch = db.batch()
    affected_uids = set()
    for p in plan:
        old_snap = asg_col.document(p["assignment_id"]).get()
        old_data = old_snap.to_dict() if old_snap.exists else {}
        batch.delete(asg_col.document(p["assignment_id"]))
        new_id = _assignment_doc_id(ev_type, p["to_table_id"], p["to_seat"])
        batch.set(
            asg_col.document(new_id),
            {
                **old_data,
                "id": new_id,
                "table_id": p["to_table_id"],
                "table_code": p["to_table_code"],
                "seat_number": int(p["to_seat"]),
                "assigned_by": "DamageRecovery",
                "note": "Moved after organiser-approved damage alert",
                "created_at": now,
            },
        )
        affected_uids.add(p["guest_uid"])
    batch.update(aref, {"status": "Resolved", "proposed_plan": plan, "resolved_at": now})
    batch.commit()

    all_tables = _load_tables(db, wedding_id, ev_type)
    all_asg = _load_assignments(db, wedding_id, ev_type)
    _sync_table_statuses(db, wedding_id, ev_type, all_tables, all_asg, now)
    sync_guest_assignment_views(db, wedding_id, affected_uids)
    _log_audit(db, wedding_id, "organiser", "DAMAGE_REASSIGN_APPROVED", f"Moved {len(plan)} seat(s) safely after alert {alert_id}", ev_type)
    return 200, {"ok": True, "moved_seats": len(plan), "plan": plan}


# ---------- Wedding / Guest / Gifts / Announcements ----------
def update_wedding(wedding_id: str, body: dict) -> dict:
    db = get_firestore()
    allowed = ("wedding_name", "couple_names", "wedding_date", "marriage_time", "marriage_venue", "reception_date", "reception_time", "reception_venue", "gift_notes")
    updates = {k: body[k].strip()[:500] for k in allowed if k in body and isinstance(body[k], str)}
    updates["updated_at"] = utc_now_iso()
    _wedding_ref(db, wedding_id).update(updates)
    w = _wedding_ref(db, wedding_id).get().to_dict()
    w["id"] = wedding_id
    _log_audit(db, wedding_id, "organiser", "WEDDING_UPDATED", "Updated wedding & venue details", "both")
    return w


def update_guest(wedding_id: str, guest_uid: str, body: dict) -> tuple[int, dict]:
    db = get_firestore()
    gref = _wedding_ref(db, wedding_id).collection("guests").document(guest_uid)
    gsnap = gref.get()
    if not gsnap.exists:
        return 404, {"error": "Guest not found."}
    g = gsnap.to_dict()
    updates = {}
    for col in ("full_name", "phone", "group_name", "family_seating_pref", "food_preference", "accessible_guest_names", "accessibility_notes"):
        if col in body and isinstance(body[col], str):
            updates[col] = normalize_phone(body[col]) if col == "phone" else body[col].strip()[:300]
    for col in ("priority_seating", "has_wheelchair", "cancelled"):
        if col in body:
            updates[col] = bool(body[col])
    for col in ("attending_count", "family_count", "wheelchair_count", "assistance_count"):
        if col in body:
            try:
                v = max(0, int(body[col]))
                if col == "attending_count":
                    v = max(1, min(20, v))
                updates[col] = v
            except (TypeError, ValueError):
                pass
    now = utc_now_iso()
    updates["updated_at"] = now
    if body.get("cancelled"):
        updates["reception_status"] = "Cancelled"
        updates["marriage_status"] = "Cancelled"
    gref.update(updates)

    if body.get("cancelled"):
        asg_col = _wedding_ref(db, wedding_id).collection("seat_assignments")
        old = [s.id for s in asg_col.where("guest_uid", "==", guest_uid).stream()]
        if old:
            batch = db.batch()
            for doc_id in old:
                batch.delete(asg_col.document(doc_id))
            batch.commit()
        for et in ("reception", "marriage"):
            _sync_table_statuses(db, wedding_id, et, _load_tables(db, wedding_id, et), _load_assignments(db, wedding_id, et), now)

    sync_guest_assignment_views(db, wedding_id, {guest_uid})
    _log_audit(db, wedding_id, "organiser", "GUEST_UPDATED", f"Updated {g.get('full_name', '')}", "both")
    updated = _strip_private(gref.get().to_dict())
    updated["id"] = guest_uid
    return 200, {"guest": updated}


def list_gifts(wedding_id: str) -> dict:
    db = get_firestore()
    wsnap = _wedding_ref(db, wedding_id).get()
    gift_notes = wsnap.to_dict().get("gift_notes", "") if wsnap.exists else ""
    gifts = []
    for s in _wedding_ref(db, wedding_id).collection("gifts").order_by("created_at", direction=gcf.Query.DESCENDING).stream():
        d = s.to_dict()
        d["id"] = s.id
        gifts.append(d)
    return {"gift_notes": gift_notes, "categories": GIFT_CATEGORIES, "gifts": gifts}


def create_gift(wedding_id: str, body: dict, image_filename: str | None = None) -> tuple[int, dict]:
    title = (body.get("title") or "").strip()
    cat = (body.get("category") or "Home Appliances").strip()
    desc = (body.get("description") or "").strip()[:500]
    link = (body.get("optional_link") or "").strip()
    if len(title) < 2:
        return 400, {"error": "Gift name is required."}
    if not validate_optional_url(link):
        return 400, {"error": "Optional link must start with http:// or https://"}
    db = get_firestore()
    now = utc_now_iso()
    doc = {
        "title": title[:140],
        "category": cat[:60],
        "description": desc,
        "optional_link": link[:500],
        "image_filename": image_filename,
        "image_url": f"/api/uploads/{image_filename}" if image_filename else None,
        "created_at": now,
        "updated_at": now,
    }
    _, ref = _wedding_ref(db, wedding_id).collection("gifts").add(doc)
    doc["id"] = ref.id
    return 201, {"gift": doc}


def update_gift(wedding_id: str, gift_id: str, body: dict, new_image_filename: str | None = None, remove_image: bool = False) -> tuple[int, dict]:
    title = (body.get("title") or "").strip()
    cat = (body.get("category") or "Home Appliances").strip()
    desc = (body.get("description") or "").strip()[:500]
    link = (body.get("optional_link") or "").strip()
    if len(title) < 2:
        return 400, {"error": "Gift name is required."}
    if not validate_optional_url(link):
        return 400, {"error": "Optional link must start with http:// or https://"}
    db = get_firestore()
    ref = _wedding_ref(db, wedding_id).collection("gifts").document(str(gift_id))
    snap = ref.get()
    if not snap.exists:
        return 404, {"error": "Gift item not found."}
    existing = snap.to_dict()
    fname = None if remove_image else (new_image_filename or existing.get("image_filename"))
    updates = {
        "title": title[:140],
        "category": cat[:60],
        "description": desc,
        "optional_link": link[:500],
        "image_filename": fname,
        "image_url": f"/api/uploads/{fname}" if fname else None,
        "updated_at": utc_now_iso(),
    }
    ref.update(updates)
    out = {**existing, **updates, "id": gift_id}
    return 200, {"gift": out}


def delete_gift(wedding_id: str, gift_id: str) -> None:
    _wedding_ref(get_firestore(), wedding_id).collection("gifts").document(str(gift_id)).delete()


def list_announcements(wedding_id: str) -> dict:
    db = get_firestore()
    anns = []
    for s in _wedding_ref(db, wedding_id).collection("announcements").order_by("created_at", direction=gcf.Query.DESCENDING).stream():
        d = s.to_dict()
        d["id"] = s.id
        anns.append(d)
    return {"announcements": anns}


def create_announcement(wedding_id: str, body: dict) -> tuple[int, dict]:
    title = (body.get("title") or "").strip()
    msg = (body.get("body") or "").strip()
    ev_type = (body.get("event_type") or "marriage").lower()
    if ev_type not in ("reception", "marriage", "both"):
        ev_type = "marriage"
    if len(title) < 3 or len(msg) < 5:
        return 400, {"error": "Title and announcement message are required."}
    now = utc_now_iso()
    doc = {"event_type": ev_type, "title": title[:140], "body": msg[:800], "created_at": now, "updated_at": now}
    _, ref = _wedding_ref(get_firestore(), wedding_id).collection("announcements").add(doc)
    doc["id"] = ref.id
    return 201, {"announcement": doc}


def delete_announcement(wedding_id: str, ann_id: str) -> None:
    _wedding_ref(get_firestore(), wedding_id).collection("announcements").document(str(ann_id)).delete()


def _csv_safe(v) -> str:
    s = "" if v is None else str(v)
    return ("'" + s) if (s and s[0] in ("=", "+", "-", "@", "\t", "\r")) else s


def export_guests_csv(wedding_id: str) -> bytes:
    data = list_guests(wedding_id)["guests"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Registration ID", "Invitation ID", "Full Name", "Phone", "Attending", "Family", "Group", "Wheelchair", "WC Count", "Priority", "Food Pref", "Reception Status", "Reception Table", "Marriage Status", "Marriage Table"])
    for g in data:
        w.writerow([
            _csv_safe(g.get("registration_id")), _csv_safe(g.get("invitation_id")),
            _csv_safe(g.get("full_name")), _csv_safe(g.get("phone")),
            g.get("attending_count", 1), g.get("family_count", 0), _csv_safe(g.get("group_name")),
            "Yes" if g.get("has_wheelchair") else "No", g.get("wheelchair_count", 0),
            "Yes" if g.get("priority_seating") else "No", _csv_safe(g.get("food_preference")),
            g.get("reception_status", "Registered"), _csv_safe(g["reception_assignment"]["summary"]),
            g.get("marriage_status", "Registered"), _csv_safe(g["marriage_assignment"]["summary"]),
        ])
    return buf.getvalue().encode("utf-8")


def get_qr_record(wedding_id: str, reg_id: str) -> dict | None:
    db = get_firestore()
    for g in _load_guests(db, wedding_id):
        if g.get("registration_id") == reg_id:
            return g
    return None


def seed_demo_data_firestore() -> None:
    """Idempotently seed the sample wedding into Firebase Auth + Firestore (when SEED_DEMO_DATA=true)."""
    db = get_firestore()
    if db.collection("wedding_codes").document("WED-2026-A82K9").get().exists:
        return

    status, res = register_organiser_and_wedding(
        {
            "full_name": "Meera Krishnan",
            "email": "meera@wedwise.ai",
            "phone": "+91 98400 77881",
            "password": "Organiser@2026",
            "wedding_name": "The Royal Ivory Celebration",
            "couple_names": "Aarav & Kavya",
            "wedding_date": "2026-12-27",
            "marriage_time": "09:30",
            "marriage_venue": "Lotus Courtyard Mandapam, Taj Coromandel, Chennai",
            "reception_date": "2026-12-27",
            "reception_time": "19:00",
            "reception_venue": "Grand Ballroom, The Leela Palace, Chennai",
            "total_capacity": 80,
            "normal_tables_count": 6,
            "seats_per_table": 8,
            "wheelchair_spaces": 4,
            "emergency_tables_count": 2,
            "gift_notes": "Your blessings mean the world to us. If you wish to gift something, these optional ideas will help us build our new home.",
        },
        forced_wedding_code="WED-2026-A82K9",
    )
    if status != 201:
        return
    wid = res["wedding"]["id"]

    sample_guests = [
        ("WWG-2026-10001", "INV-101", "Rajesh & Sunita Malhotra", "9840100001", 4, 3, "Malhotra Family", "Together near stage", True, 1, 1, "Mr. Rajesh Malhotra", "Needs wheelchair space & step-free ramp near front exit", "Vegetarian", True, "Arrived"),
        ("WWG-2026-10002", "INV-102", "Dr. Kavita Subramanian", "9840100002", 2, 1, "Bride Elders", "Quiet front row table", True, 1, 1, "Mrs. Shanthi (Grandmother)", "Close to accessible restroom", "Jain Vegetarian", True, "Arrived"),
        ("WWG-2026-10003", "INV-103", "Vikramaditya Rao", "9840100003", 5, 4, "Rao Cousins", "Keep all cousins together", False, 0, 0, "", "", "Non-Vegetarian", True, "Registered"),
        ("WWG-2026-10004", "INV-104", "Ananya & Rohan Mehta", "9840100004", 3, 2, "Mehta Family", "Near bride's family", False, 0, 0, "", "", "Vegetarian", False, "Arrived"),
        ("WWG-2026-10005", "INV-105", "Pranav Deshmukh", "9840100005", 4, 3, "College Friends", "Same table as friends", False, 0, 0, "", "", "Non-Vegetarian", False, "Registered"),
        ("WWG-2026-10006", "INV-106", "Sneha Iyer", "9840100006", 2, 1, "College Friends", "Near dance floor", False, 0, 0, "", "", "Vegan", False, "Registered"),
    ]
    for reg_id, inv_id, name, phone, att, fam, grp, pref, hw, wc, ast, anames, anotes, food, prio, r_stat in sample_guests:
        register_guest(
            {
                "wedding_code": "WED-2026-A82K9",
                "full_name": name,
                "invitation_id": inv_id,
                "phone": phone,
                "password": "Guest@2026",
                "attending_count": att,
                "family_count": fam,
                "group_name": grp,
                "family_seating_pref": pref,
                "has_wheelchair": hw,
                "wheelchair_count": wc,
                "assistance_count": ast,
                "accessible_guest_names": anames,
                "accessibility_notes": anotes,
                "food_preference": food,
                "priority_seating": prio,
            },
            override_reg_id=reg_id,
            pre_status=r_stat,
        )

    run_ai_seating_allocation(wid, "reception", preserve_existing=False)
    run_ai_seating_allocation(wid, "marriage", preserve_existing=False)

    for title, cat, desc, link in [
        ("Espresso & Pour-Over Coffee Station", "Home Appliances", "A compact espresso maker or matte brass pour-over kettle for our morning ritual.", "https://www.amazon.in/s?k=espresso+maker"),
        ("Cast-Iron Dutch Oven & Cookware Set", "Kitchen Equipment", "Ivory or sage-green enamelled Dutch oven ideal for family dinners.", "https://www.amazon.in/s?k=cast+iron+dutch+oven"),
        ("Champagne Gold Linen Bedding Voucher", "Gift Vouchers", "Flexible home-decor gift card so we can match our bedroom palette.", "https://www.nicobar.com"),
    ]:
        create_gift(wid, {"title": title, "category": cat, "description": desc, "optional_link": link})

    create_announcement(wid, {"event_type": "marriage", "title": "Muhurtham Seating Opens at 8:45 AM", "body": "Priority and wheelchair-assisted guests are invited to arrive via the East Lotus Gate for direct ramp access."})
    create_announcement(wid, {"event_type": "reception", "title": "QR Code Check-In at Grand Ballroom", "body": "Please keep your downloaded WedWise AI QR code ready at the welcome desk for instant table guidance."})
