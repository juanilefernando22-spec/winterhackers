"""Security, authentication, session, code generation, and validation helpers."""
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie

from .config import COOKIE_SECURE, SESSION_COOKIE_NAME, SESSION_TTL_HOURS
from .db import utc_now_iso

PBKDF2_ITERATIONS = 260_000
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+?[0-9][0-9\-\s]{7,15}$")
URL_RE = re.compile(r"^https?://[^\s]+$", re.I)
ALPHANUM = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iter_str)
        )
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def normalize_phone(phone: str) -> str:
    return re.sub(r"[\s\-]+", "", (phone or "").strip())


def validate_email(email: str) -> bool:
    return bool(email and len(email) <= 190 and EMAIL_RE.match(email.strip()))


def validate_phone(phone: str) -> bool:
    cleaned = (phone or "").strip()
    digits = re.sub(r"\D", "", cleaned)
    return bool(PHONE_RE.match(cleaned) and 8 <= len(digits) <= 15)


def validate_optional_url(url: str) -> bool:
    if not url:
        return True
    return bool(len(url) <= 500 and URL_RE.match(url.strip()))


def validate_password_strength(password: str) -> tuple[bool, str]:
    if not isinstance(password, str) or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return False, "Password must contain at least one letter and one number."
    return True, ""


def generate_wedding_code(conn, year: int = 2026) -> str:
    """Generate unique wedding organiser code like WED-2026-A82K9."""
    for _ in range(100):
        suffix = "".join(secrets.choice(ALPHANUM) for _ in range(5))
        code = f"WED-{year}-{suffix}"
        if not conn.execute("SELECT 1 FROM weddings WHERE wedding_code = ?", (code,)).fetchone():
            return code
    return f"WED-{year}-{secrets.token_hex(3).upper()}"


def generate_registration_id(conn) -> str:
    """Generate unique guest registration ID like WWG-2026-48129."""
    for _ in range(100):
        num = secrets.randbelow(89999) + 10000
        rid = f"WWG-2026-{num}"
        if not conn.execute("SELECT 1 FROM guests WHERE registration_id = ?", (rid,)).fetchone():
            return rid
    return f"WWG-{secrets.token_hex(4).upper()}"


def generate_qr_token() -> str:
    return f"WWQR-{secrets.token_urlsafe(12).replace('-', '').replace('_', '')[:14].upper()}"


def create_session(conn, role: str, user_id: int, wedding_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    expires = now + timedelta(hours=SESSION_TTL_HOURS)
    conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now.isoformat(),))
    conn.execute(
        """
        INSERT INTO sessions (token_hash, role, user_id, wedding_id, created_at, expires_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (hash_token(token), role, user_id, wedding_id, now.isoformat(), expires.isoformat()),
    )
    return token


def revoke_session(conn, token: str) -> None:
    if token:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token),))


def get_session(conn, token: str):
    if not token:
        return None
    row = conn.execute(
        "SELECT token_hash, role, user_id, wedding_id, expires_at FROM sessions WHERE token_hash = ?",
        (hash_token(token),),
    ).fetchone()
    if not row:
        return None
    if row["expires_at"] <= utc_now_iso():
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (row["token_hash"],))
        return None
    return dict(row)


def extract_token(headers) -> str:
    auth_header = headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        tok = auth_header[7:].strip()
        if tok:
            return tok
    cookie_header = headers.get("Cookie", "")
    if cookie_header:
        c = SimpleCookie()
        try:
            c.load(cookie_header)
            if SESSION_COOKIE_NAME in c:
                return c[SESSION_COOKIE_NAME].value
        except Exception:
            pass
    return ""


def build_session_cookie(token: str) -> str:
    parts = [
        f"{SESSION_COOKIE_NAME}={token}",
        "Path=/",
        "HttpOnly",
        "SameSite=Lax",
        f"Max-Age={SESSION_TTL_HOURS * 3600}",
    ]
    if COOKIE_SECURE:
        parts.append("Secure")
    return "; ".join(parts)


def build_clear_cookie() -> str:
    parts = [
        f"{SESSION_COOKIE_NAME}=",
        "Path=/",
        "HttpOnly",
        "SameSite=Lax",
        "Max-Age=0",
    ]
    if COOKIE_SECURE:
        parts.append("Secure")
    return "; ".join(parts)
