"""Configuration loader for WedWise AI – Firebase Firestore & Auth edition."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
FRONTEND_DIR = BASE_DIR / "frontend"
DATA_DIR = BACKEND_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"

# Load local .env if present (never commit .env to git)
load_dotenv(BASE_DIR / ".env", override=False)

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8080"))

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

# Firebase environment configuration
FIREBASE_PROJECT_ID = (os.environ.get("FIREBASE_PROJECT_ID") or "").strip()
FIREBASE_API_KEY = (os.environ.get("FIREBASE_API_KEY") or "").strip()
FIREBASE_AUTH_DOMAIN = (os.environ.get("FIREBASE_AUTH_DOMAIN") or "").strip()
FIREBASE_STORAGE_BUCKET = (os.environ.get("FIREBASE_STORAGE_BUCKET") or "").strip()
FIREBASE_MESSAGING_SENDER_ID = (os.environ.get("FIREBASE_MESSAGING_SENDER_ID") or "").strip()
FIREBASE_APP_ID = (os.environ.get("FIREBASE_APP_ID") or "").strip()
FIREBASE_MEASUREMENT_ID = (os.environ.get("FIREBASE_MEASUREMENT_ID") or "").strip()

FIREBASE_SERVICE_ACCOUNT_PATH = (
    os.environ.get("FIREBASE_SERVICE_ACCOUNT_PATH")
    or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    or ""
).strip()
FIREBASE_SERVICE_ACCOUNT_JSON = (os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON") or "").strip()

FIREBASE_USE_EMULATOR = os.environ.get("FIREBASE_USE_EMULATOR", "false").lower() == "true"
FIRESTORE_EMULATOR_HOST = (os.environ.get("FIRESTORE_EMULATOR_HOST") or "127.0.0.1:8085").strip()
FIREBASE_AUTH_EMULATOR_HOST = (os.environ.get("FIREBASE_AUTH_EMULATOR_HOST") or "127.0.0.1:9099").strip()

SEED_DEMO_DATA = os.environ.get("SEED_DEMO_DATA", "false").lower() == "true"

# Optional legacy settings retained for compatibility
SESSION_TTL_HOURS = int(os.environ.get("SESSION_TTL_HOURS", "24"))
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "false").lower() == "true"
SESSION_COOKIE_NAME = "wedwise_session"

# Keep SQLite path constant defined only for legacy migration reference
SQLITE_PATH = Path(os.environ.get("SQLITE_PATH", str(DATA_DIR / "wedwise.db")))
if not SQLITE_PATH.is_absolute():
    SQLITE_PATH = BASE_DIR / SQLITE_PATH


def get_public_firebase_config() -> dict:
    """Return ONLY safe public Firebase Web SDK configuration values.
    Never returns service account paths, private keys, or secrets.
    """
    project_id = FIREBASE_PROJECT_ID or ("demo-wedwise-ai" if FIREBASE_USE_EMULATOR else "")
    api_key = FIREBASE_API_KEY or ("demo-api-key" if FIREBASE_USE_EMULATOR else "")
    auth_domain = FIREBASE_AUTH_DOMAIN or (f"{project_id}.firebaseapp.com" if project_id else "")
    configured = bool(FIREBASE_USE_EMULATOR or (project_id and api_key and FIREBASE_APP_ID))
    return {
        "configured": configured,
        "useEmulator": FIREBASE_USE_EMULATOR,
        "emulators": {
            "firestoreHost": FIRESTORE_EMULATOR_HOST.split(":")[0] if FIREBASE_USE_EMULATOR else None,
            "firestorePort": int(FIRESTORE_EMULATOR_HOST.split(":")[1]) if FIREBASE_USE_EMULATOR and ":" in FIRESTORE_EMULATOR_HOST else 8085,
            "authUrl": f"http://{FIREBASE_AUTH_EMULATOR_HOST}" if FIREBASE_USE_EMULATOR else None,
        }
        if FIREBASE_USE_EMULATOR
        else None,
        "config": {
            "apiKey": api_key,
            "authDomain": auth_domain,
            "projectId": project_id,
            "storageBucket": FIREBASE_STORAGE_BUCKET,
            "messagingSenderId": FIREBASE_MESSAGING_SENDER_ID,
            "appId": FIREBASE_APP_ID,
            **({"measurementId": FIREBASE_MEASUREMENT_ID} if FIREBASE_MEASUREMENT_ID else {}),
        },
    }
