"""Firebase Admin SDK initialization, ID token verification, and Auth REST password verification."""
import json
import os
import threading
import urllib.error
import urllib.request
from pathlib import Path

import firebase_admin
from firebase_admin import auth as fb_auth
from firebase_admin import credentials, firestore

from .config import (
    BASE_DIR,
    FIREBASE_API_KEY,
    FIREBASE_AUTH_EMULATOR_HOST,
    FIREBASE_PROJECT_ID,
    FIREBASE_SERVICE_ACCOUNT_JSON,
    FIREBASE_SERVICE_ACCOUNT_PATH,
    FIREBASE_USE_EMULATOR,
    FIRESTORE_EMULATOR_HOST,
)

_lock = threading.Lock()
_app = None
_db = None


class FirebaseConfigError(RuntimeError):
    """Raised when Firebase environment configuration is missing or invalid."""


class FirebaseAuthError(RuntimeError):
    """Raised when authentication or password verification fails."""


def init_firebase():
    """Initialize Firebase Admin SDK & Firestore client once from environment variables."""
    global _app, _db
    if _app is not None and _db is not None:
        return _app, _db

    with _lock:
        if _app is not None and _db is not None:
            return _app, _db

        if FIREBASE_USE_EMULATOR:
            os.environ["FIRESTORE_EMULATOR_HOST"] = FIRESTORE_EMULATOR_HOST
            os.environ["FIREBASE_AUTH_EMULATOR_HOST"] = FIREBASE_AUTH_EMULATOR_HOST
            project_id = FIREBASE_PROJECT_ID or "demo-wedwise-ai"
            if not firebase_admin._apps:
                _app = firebase_admin.initialize_app(options={"projectId": project_id})
            else:
                _app = firebase_admin.get_app()
            _db = firestore.client(app=_app)
            return _app, _db

        if not FIREBASE_PROJECT_ID:
            raise FirebaseConfigError(
                "FIREBASE_PROJECT_ID is missing. Copy .env.example to .env and fill in your Firebase project settings."
            )

        options = {"projectId": FIREBASE_PROJECT_ID}
        cred = None
        if FIREBASE_SERVICE_ACCOUNT_JSON:
            try:
                sa_info = json.loads(FIREBASE_SERVICE_ACCOUNT_JSON)
                cred = credentials.Certificate(sa_info)
            except Exception as exc:
                raise FirebaseConfigError(f"Invalid FIREBASE_SERVICE_ACCOUNT_JSON: {exc}") from exc
        elif FIREBASE_SERVICE_ACCOUNT_PATH:
            sa_path = Path(FIREBASE_SERVICE_ACCOUNT_PATH)
            if not sa_path.is_absolute():
                sa_path = BASE_DIR / sa_path
            if not sa_path.is_file():
                raise FirebaseConfigError(
                    f"Service account file not found at configured path: {sa_path}"
                )
            cred = credentials.Certificate(str(sa_path))
        else:
            # Try Application Default Credentials (e.g., gcloud auth application-default login / Cloud Run)
            try:
                cred = credentials.ApplicationDefault()
            except Exception as exc:
                raise FirebaseConfigError(
                    "Missing Firebase Admin credentials. Set GOOGLE_APPLICATION_CREDENTIALS, "
                    "FIREBASE_SERVICE_ACCOUNT_PATH, or FIREBASE_SERVICE_ACCOUNT_JSON in .env."
                ) from exc

        if not firebase_admin._apps:
            _app = firebase_admin.initialize_app(cred, options=options)
        else:
            _app = firebase_admin.get_app()
        _db = firestore.client(app=_app)
        return _app, _db


def get_firestore():
    _, db = init_firebase()
    return db


def get_auth_client():
    init_firebase()
    return fb_auth


def extract_bearer_token(headers) -> str:
    auth_header = headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    return ""


def verify_id_token(token: str) -> dict:
    """Verify a Firebase Auth ID token using Firebase Admin SDK."""
    if not token:
        raise FirebaseAuthError("Missing authentication token.")
    init_firebase()
    try:
        decoded = fb_auth.verify_id_token(token, check_revoked=not FIREBASE_USE_EMULATOR)
        return decoded
    except Exception as exc:
        raise FirebaseAuthError("Invalid or expired session token. Please sign in again.") from exc


def mint_custom_token(uid: str, claims: dict | None = None) -> str:
    """Create a Firebase Custom Token for the authenticated user."""
    init_firebase()
    raw = fb_auth.create_custom_token(uid, developer_claims=claims or {})
    return raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)


def verify_password_with_firebase(email: str, password: str) -> dict:
    """Verify email/password natively against Firebase Auth (zero passwords stored in Firestore)."""
    if FIREBASE_USE_EMULATOR:
        url = (
            f"http://{FIREBASE_AUTH_EMULATOR_HOST}"
            f"/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=demo-api-key"
        )
    else:
        if not FIREBASE_API_KEY:
            raise FirebaseConfigError(
                "FIREBASE_API_KEY is missing in .env (required for Firebase Auth password verification)."
            )
        url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={FIREBASE_API_KEY}"

    payload = json.dumps(
        {
            "email": email,
            "password": password,
            "returnSecureToken": True,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="ignore")
        msg = "Invalid login credentials."
        try:
            err_code = json.loads(raw).get("error", {}).get("message", "")
            if "USER_DISABLED" in err_code:
                msg = "This account has been disabled."
            elif "TOO_MANY_ATTEMPTS" in err_code:
                msg = "Too many failed attempts. Please wait and try again."
        except Exception:
            pass
        raise FirebaseAuthError(msg) from exc
    except urllib.error.URLError as exc:
        raise FirebaseConfigError(f"Could not reach Firebase Auth service: {exc.reason}") from exc
