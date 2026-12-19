from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import Guest, Organiser, UserRole, WeddingEvent

SECRET_KEY = os.environ.get("WEDWISE_JWT_SECRET") or secrets.token_urlsafe(32)
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 48

security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    try:
        scheme, salt, hex_digest = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 120_000)
        return hmac.compare_digest(dk.hex(), hex_digest)
    except Exception:
        return False


def generate_wedding_code(year: Optional[int] = None) -> str:
    yr = year or datetime.now(timezone.utc).year
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    suffix = "".join(secrets.choice(alphabet) for _ in range(5))
    return f"WED-{yr}-{suffix}"


def generate_unique_wedding_code(db: Session, year: Optional[int] = None) -> str:
    for _ in range(25):
        code = generate_wedding_code(year)
        exists = db.query(WeddingEvent).filter(WeddingEvent.organiser_code == code).first()
        if not exists:
            return code
    return f"WED-{year or 2026}-{secrets.token_hex(3).upper()}"


def generate_registration_id(wedding_code: str) -> str:
    short = wedding_code.split("-")[-1][:4]
    digits = "".join(secrets.choice(string.digits) for _ in range(4))
    alpha = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(2))
    return f"WWG-{short}-{alpha}{digits}"


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token",
        )


def get_current_claims(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> dict:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    return decode_token(credentials.credentials)


def get_current_organiser(
    claims: dict = Depends(get_current_claims),
    db: Session = Depends(get_db),
) -> tuple[Organiser, WeddingEvent]:
    role = claims.get("role")
    if role not in (UserRole.ORGANISER.value, UserRole.STAFF.value):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organiser access required",
        )
    org_id = claims.get("sub")
    wedding_id = claims.get("wedding_id")
    organiser = db.query(Organiser).filter(Organiser.id == int(org_id)).first()
    if not organiser:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Organiser account not found")
    wedding = (
        db.query(WeddingEvent)
        .filter(WeddingEvent.id == int(wedding_id), WeddingEvent.organiser_id == organiser.id)
        .first()
    )
    if not wedding:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorised access to wedding event")
    return organiser, wedding


def get_current_guest(
    claims: dict = Depends(get_current_claims),
    db: Session = Depends(get_db),
) -> Guest:
    if claims.get("role") != UserRole.GUEST.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Guest portal access required")
    guest_id = claims.get("sub")
    wedding_id = claims.get("wedding_id")
    guest = (
        db.query(Guest)
        .filter(Guest.id == int(guest_id), Guest.wedding_id == int(wedding_id))
        .first()
    )
    if not guest:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Guest registration not found")
    return guest
