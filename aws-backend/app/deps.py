"""Authentication, RBAC, and wedding-isolation FastAPI dependencies."""
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .models import GuestAccount, GuestRegistration, Organiser, WeddingEvent
from .services.auth_service import AuthError, ServiceNotConfiguredError, verify_bearer_token


@dataclass
class AuthPrincipal:
    sub: str
    role: str
    provider: str
    organiser: Organiser | None = None
    guest_account: GuestAccount | None = None
    guest_registration: GuestRegistration | None = None


def _extract_token(request: Request) -> str:
    hdr = request.headers.get("Authorization", "")
    if hdr.startswith("Bearer "):
        return hdr[7:].strip()
    return ""


def get_current_principal(request: Request, db: Session = Depends(get_db)) -> AuthPrincipal:
    token = _extract_token(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    try:
        claims = verify_bearer_token(token)
    except ServiceNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail={"error": str(exc), "code": exc.code}) from exc
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    sub = claims["sub"]
    role = claims["role"]
    if role == "organiser":
        org = db.scalar(select(Organiser).where(Organiser.cognito_sub == sub))
        if not org:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Organiser account not found.")
        return AuthPrincipal(sub=sub, role="organiser", provider=claims["provider"], organiser=org)
    if role == "guest":
        acc = db.scalar(select(GuestAccount).where(GuestAccount.cognito_sub == sub))
        if not acc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Guest account not found.")
        reg = db.scalar(select(GuestRegistration).where(GuestRegistration.guest_account_id == acc.id))
        if not reg:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Guest registration not found.")
        return AuthPrincipal(sub=sub, role="guest", provider=claims["provider"], guest_account=acc, guest_registration=reg)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid role claim.")


def require_organiser(p: AuthPrincipal = Depends(get_current_principal)) -> AuthPrincipal:
    if p.role != "organiser" or not p.organiser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organiser access required.")
    return p


def ensure_organiser_owns_wedding(db: Session, p: AuthPrincipal, wedding_id: int) -> WeddingEvent:
    w = db.get(WeddingEvent, wedding_id)
    if not w or not p.organiser or w.organiser_id != p.organiser.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Wedding event not found or access denied.")
    return w


def ensure_member_of_wedding(db: Session, p: AuthPrincipal, wedding_id: int) -> WeddingEvent:
    w = db.get(WeddingEvent, wedding_id)
    if not w:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Wedding event not found.")
    if p.role == "organiser" and p.organiser and w.organiser_id == p.organiser.id:
        return w
    if p.role == "guest" and p.guest_registration and p.guest_registration.wedding_id == wedding_id:
        return w
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this wedding event.")
