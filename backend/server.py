"""WedWise AI – Firebase Firestore & Authentication REST API & Static SPA Server."""
import base64
import json
import mimetypes
import re
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .config import (
    ALLOWED_IMAGE_EXTENSIONS,
    FIREBASE_USE_EMULATOR,
    FRONTEND_DIR,
    HOST,
    MAX_UPLOAD_BYTES,
    PORT,
    SEED_DEMO_DATA,
    UPLOAD_DIR,
    get_public_firebase_config,
)
from .firebase_app import (
    FirebaseAuthError,
    FirebaseConfigError,
    extract_bearer_token,
    init_firebase,
    verify_id_token,
)
from .firestore_repo import (
    EVENT_TYPES,
    GIFT_CATEGORIES,
    add_walk_in,
    approve_damage_plan,
    checkin_guest,
    create_announcement,
    create_gift,
    decide_emergency,
    delete_announcement,
    delete_gift,
    export_guests_csv,
    get_auth_profile,
    get_damage_alerts,
    get_emergencies,
    get_guest_dashboard,
    get_overview,
    get_qr_record,
    get_seating_map,
    list_announcements,
    list_gifts,
    list_guests,
    login_guest,
    login_organiser,
    register_guest,
    register_organiser_and_wedding,
    run_ai_seating_allocation,
    search_checkin,
    seed_demo_data_firestore,
    set_table_condition,
    update_gift,
    update_guest,
    update_wedding,
    validate_and_move_guest,
    validate_wedding_code,
)
from .qr_gen import render_qr_svg

SAFE_FILENAME_RE = re.compile(r"^[a-f0-9]{24}\.(png|jpg|jpeg|webp|gif)$")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_\-]{1,128}$")


def _detect_image_ext(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return ".gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def _save_base64_image(data_url: str) -> tuple[str | None, str | None]:
    if not data_url:
        return None, None
    m = re.match(r"^data:image/(png|jpeg|jpg|webp|gif);base64,(.+)$", data_url, re.S)
    if not m:
        return None, "Invalid image format. Upload PNG, JPG, WEBP, or GIF."
    try:
        raw = base64.b64decode(m.group(2), validate=True)
    except Exception:
        return None, "Corrupted image upload."
    if len(raw) > MAX_UPLOAD_BYTES:
        return None, "Image must be 2 MB or smaller."
    ext = _detect_image_ext(raw)
    if not ext or ext not in ALLOWED_IMAGE_EXTENSIONS:
        return None, "Unsupported image file signature."
    name = f"{secrets.token_hex(12)}{ext}"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / name).write_bytes(raw)
    return name, None


class WedWiseHandler(BaseHTTPRequestHandler):
    server_version = "WedWiseAI/2.0-Firebase"

    def log_message(self, fmt, *args):
        sys.stderr.write(f"[WedWise] {self.address_string()} - {fmt % args}\n")

    def _add_headers(self, content_type: str | None = None):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        if content_type and content_type.startswith("text/html"):
            emu_connect = " http://127.0.0.1:* http://localhost:* ws://127.0.0.1:* ws://localhost:*" if FIREBASE_USE_EMULATOR else ""
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; "
                "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                "font-src 'self' https://fonts.gstatic.com data:; "
                "img-src 'self' data: blob: https://*.googleapis.com https://*.googleusercontent.com; "
                "script-src 'self' https://www.gstatic.com; "
                f"connect-src 'self' https://www.gstatic.com https://identitytoolkit.googleapis.com https://securetoken.googleapis.com https://firestore.googleapis.com https://firebase.googleapis.com https://*.firebaseio.com wss://*.firebaseio.com wss://firestore.googleapis.com{emu_connect}; "
                "media-src 'self' blob:; "
                "frame-ancestors 'none';",
            )

    def _send_json(self, status: int, payload: dict, extra: dict | None = None):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self._add_headers("application/json")
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _send_bytes(self, status: int, raw: bytes, ctype: str, extra: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self._add_headers(ctype)
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self):
        hdr = self.headers.get("Content-Length")
        if not hdr:
            return {}, None
        try:
            length = int(hdr)
        except ValueError:
            return None, "Invalid Content-Length."
        if length > 4 * 1024 * 1024:
            return None, "Request too large."
        raw = self.rfile.read(length)
        if not raw:
            return {}, None
        try:
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                return None, "JSON body must be an object."
            return data, None
        except Exception:
            return None, "Malformed JSON payload."

    def _require_auth(self, expected_role: str | None = None) -> dict | None:
        token = extract_bearer_token(self.headers)
        if not token:
            self._send_json(401, {"error": "Please sign in to continue."})
            return None
        try:
            decoded = verify_id_token(token)
        except FirebaseAuthError as exc:
            self._send_json(401, {"error": str(exc)})
            return None
        role = decoded.get("role")
        wid = decoded.get("wedding_id")
        if not role or not wid:
            self._send_json(403, {"error": "Account is missing wedding role assignment."})
            return None
        if expected_role and role != expected_role:
            self._send_json(403, {"error": f"Access denied. Strictly for {expected_role} accounts."})
            return None
        return decoded

    def _handle_exception(self, method: str, path: str, exc: Exception):
        if isinstance(exc, FirebaseConfigError):
            sys.stderr.write(f"[WedWise CONFIG] {method} {path}: {exc}\n")
            return self._send_json(503, {"error": str(exc), "code": "FIREBASE_NOT_CONFIGURED"})
        if isinstance(exc, FirebaseAuthError):
            return self._send_json(401, {"error": str(exc)})
        sys.stderr.write(f"[WedWise ERROR] {method} {path}: {exc}\n")
        return self._send_json(500, {"error": "Internal server error."})

    def do_GET(self):
        p = urlparse(self.path)
        try:
            if p.path.startswith("/api/"):
                self._api_get(p.path, parse_qs(p.query))
            else:
                self._serve_static(p.path)
        except Exception as exc:
            self._handle_exception("GET", p.path, exc)

    def do_POST(self):
        p = urlparse(self.path)
        try:
            self._api_post(p.path)
        except Exception as exc:
            self._handle_exception("POST", p.path, exc)

    def do_PUT(self):
        p = urlparse(self.path)
        try:
            self._api_put(p.path)
        except Exception as exc:
            self._handle_exception("PUT", p.path, exc)

    def do_PATCH(self):
        p = urlparse(self.path)
        try:
            self._api_patch(p.path)
        except Exception as exc:
            self._handle_exception("PATCH", p.path, exc)

    def do_DELETE(self):
        p = urlparse(self.path)
        try:
            self._api_delete(p.path)
        except Exception as exc:
            self._handle_exception("DELETE", p.path, exc)

    def _serve_static(self, req_path: str):
        clean = unquote(req_path.split("?", 1)[0])
        if clean in ("/", ""):
            target = FRONTEND_DIR / "index.html"
        else:
            rel = clean.lstrip("/")
            cand = (FRONTEND_DIR / rel).resolve()
            if not str(cand).startswith(str(FRONTEND_DIR.resolve())):
                return self._send_json(403, {"error": "Forbidden"})
            if cand.is_file():
                target = cand
            elif "." in Path(rel).name:
                return self._send_json(404, {"error": "Asset not found."})
            else:
                target = FRONTEND_DIR / "index.html"
        if not target.is_file():
            return self._send_json(404, {"error": "Frontend not found."})
        ctype, _ = mimetypes.guess_type(str(target))
        if target.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif target.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif target.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        elif target.suffix == ".svg":
            ctype = "image/svg+xml"
        raw = target.read_bytes()
        cache = "no-cache" if target.suffix == ".html" else "public, max-age=300"
        self._send_bytes(200, raw, ctype or "application/octet-stream", {"Cache-Control": cache})

    # ---------- GET API ----------
    def _api_get(self, path: str, qs: dict):
        if path == "/api/health":
            fb_cfg = get_public_firebase_config()
            return self._send_json(
                200,
                {
                    "status": "ok",
                    "app": "WedWise AI",
                    "backend": "firebase",
                    "firebase_configured": fb_cfg["configured"],
                    "use_emulator": fb_cfg["useEmulator"],
                    "project_id": fb_cfg["config"]["projectId"] or None,
                    "gift_categories": GIFT_CATEGORIES,
                },
            )

        if path == "/api/firebase-config":
            return self._send_json(200, get_public_firebase_config())

        if path == "/api/weddings/validate-code":
            code = (qs.get("code", [""])[0] or "").strip().upper()
            if not code:
                return self._send_json(400, {"valid": False, "error": "Please enter a Wedding Code."})
            w = validate_wedding_code(code)
            if not w:
                return self._send_json(404, {"valid": False, "error": "Invalid Wedding Code. Please check with your organiser."})
            return self._send_json(200, {"valid": True, "wedding": w})

        if path.startswith("/api/uploads/"):
            filename = path[len("/api/uploads/"):]
            if not SAFE_FILENAME_RE.match(filename):
                return self._send_json(404, {"error": "Not found."})
            target = (UPLOAD_DIR / filename).resolve()
            if not str(target).startswith(str(UPLOAD_DIR.resolve())) or not target.is_file():
                return self._send_json(404, {"error": "File not found."})
            ctype, _ = mimetypes.guess_type(str(target))
            return self._send_bytes(200, target.read_bytes(), ctype or "application/octet-stream", {"Cache-Control": "public, max-age=600"})

        if path == "/api/auth/me":
            token = extract_bearer_token(self.headers)
            if not token:
                return self._send_json(200, {"authenticated": False, "role": None, "user": None, "wedding": None})
            try:
                decoded = verify_id_token(token)
            except FirebaseAuthError:
                return self._send_json(200, {"authenticated": False, "role": None, "user": None, "wedding": None})
            return self._send_json(200, get_auth_profile(decoded))

        m = re.match(r"^/api/qr/([A-Za-z0-9\-]+)$", path)
        if m:
            reg_id = m.group(1)
            dl = qs.get("download", ["0"])[0] == "1"
            s = self._require_auth()
            if not s:
                return
            g = get_qr_record(s["wedding_id"], reg_id)
            if not g:
                return self._send_json(404, {"error": "QR record not found."})
            if s.get("role") == "guest" and g.get("uid") != s.get("uid"):
                return self._send_json(403, {"error": "You can only access your own QR code."})
            payload = f"WW|{g['registration_id']}|{g['qr_token']}"
            svg = render_qr_svg(payload, fg="#2D2622", bg="#FFFFFF", quiet_zone=4, size_px=300)
            extra = {"Cache-Control": "private, max-age=300"}
            if dl:
                extra["Content-Disposition"] = f'attachment; filename="wedwise-qr-{g["registration_id"]}.svg"'
            return self._send_bytes(200, svg.encode("utf-8"), "image/svg+xml; charset=utf-8", extra)

        if path == "/api/organiser/overview":
            ev_type = (qs.get("event_type", ["reception"])[0] or "reception").lower()
            if ev_type not in EVENT_TYPES:
                ev_type = "reception"
            s = self._require_auth("organiser")
            if not s:
                return
            return self._send_json(200, get_overview(s["wedding_id"], ev_type))

        if path == "/api/organiser/guests":
            s = self._require_auth("organiser")
            if not s:
                return
            ev_type = (qs.get("event_type", ["reception"])[0] or "reception").lower()
            if ev_type not in EVENT_TYPES:
                ev_type = "reception"
            return self._send_json(
                200,
                list_guests(
                    s["wedding_id"],
                    search=qs.get("search", [""])[0],
                    wc_filter=qs.get("wheelchair", ["All"])[0],
                    prio_filter=qs.get("priority", ["All"])[0],
                    att_filter=qs.get("attendance", ["All"])[0],
                    event_type=ev_type,
                    sort_by=qs.get("sort", ["created_at"])[0],
                ),
            )

        if path == "/api/organiser/seating-map":
            ev_type = (qs.get("event_type", ["reception"])[0] or "reception").lower()
            if ev_type not in EVENT_TYPES:
                ev_type = "reception"
            s = self._require_auth("organiser")
            if not s:
                return
            return self._send_json(200, get_seating_map(s["wedding_id"], ev_type))

        if path == "/api/organiser/emergencies":
            ev_type = (qs.get("event_type", ["reception"])[0] or "reception").lower()
            if ev_type not in EVENT_TYPES:
                ev_type = "reception"
            s = self._require_auth("organiser")
            if not s:
                return
            return self._send_json(200, get_emergencies(s["wedding_id"], ev_type))

        if path == "/api/organiser/damage-alerts":
            ev_type = (qs.get("event_type", ["reception"])[0] or "reception").lower()
            if ev_type not in EVENT_TYPES:
                ev_type = "reception"
            s = self._require_auth("organiser")
            if not s:
                return
            return self._send_json(200, get_damage_alerts(s["wedding_id"], ev_type))

        if path == "/api/organiser/export-guests":
            s = self._require_auth("organiser")
            if not s:
                return
            raw_csv = export_guests_csv(s["wedding_id"])
            return self._send_bytes(200, raw_csv, "text/csv; charset=utf-8", {"Content-Disposition": 'attachment; filename="wedwise-guests.csv"'})

        if path == "/api/organiser/checkin/search":
            s = self._require_auth("organiser")
            if not s:
                return
            q = qs.get("q", [""])[0]
            ev_type = (qs.get("event_type", ["reception"])[0] or "reception").lower()
            if ev_type not in EVENT_TYPES:
                ev_type = "reception"
            return self._send_json(200, search_checkin(s["wedding_id"], q, ev_type))

        if path == "/api/gifts":
            s = self._require_auth()
            if not s:
                return
            return self._send_json(200, list_gifts(s["wedding_id"]))

        if path == "/api/announcements":
            s = self._require_auth()
            if not s:
                return
            return self._send_json(200, list_announcements(s["wedding_id"]))

        if path == "/api/guest/dashboard":
            s = self._require_auth("guest")
            if not s:
                return
            code, payload = get_guest_dashboard(s["wedding_id"], s["uid"])
            return self._send_json(code, payload)

        return self._send_json(404, {"error": "API endpoint not found."})

    # ---------- POST API ----------
    def _api_post(self, path: str):
        body, err = self._read_json()
        if err:
            return self._send_json(400, {"error": err})

        if path == "/api/auth/logout":
            return self._send_json(200, {"ok": True})

        if path == "/api/organiser/register":
            code, payload = register_organiser_and_wedding(body)
            return self._send_json(code, payload)

        if path == "/api/organiser/login":
            code, payload = login_organiser(
                body.get("email") or "",
                body.get("password") or "",
                body.get("wedding_code") or "",
            )
            return self._send_json(code, payload)

        if path == "/api/guest/register":
            code, payload = register_guest(body)
            return self._send_json(code, payload)

        if path == "/api/guest/login":
            code, payload = login_guest(
                body.get("wedding_code") or "",
                body.get("identifier") or body.get("phone") or "",
                body.get("password") or "",
            )
            return self._send_json(code, payload)

        if path == "/api/organiser/allocate":
            s = self._require_auth("organiser")
            if not s:
                return
            ev_type = (body.get("event_type") or "reception").lower()
            if ev_type not in EVENT_TYPES:
                return self._send_json(400, {"error": "Invalid event type."})
            return self._send_json(200, run_ai_seating_allocation(s["wedding_id"], ev_type, bool(body.get("preserve_existing", True))))

        if path == "/api/organiser/move-guest":
            s = self._require_auth("organiser")
            if not s:
                return
            ev_type = (body.get("event_type") or "reception").lower()
            guest_uid = str(body.get("guest_id") or "").strip()
            target_table_id = str(body.get("target_table_id") or "").strip()
            if ev_type not in EVENT_TYPES or not guest_uid or not target_table_id:
                return self._send_json(400, {"error": "Valid guest, target table, and event type are required."})
            code, payload = validate_and_move_guest(s["wedding_id"], ev_type, guest_uid, target_table_id)
            return self._send_json(code, payload)

        if path == "/api/organiser/checkin":
            s = self._require_auth("organiser")
            if not s:
                return
            raw_code = (body.get("qr_payload") or body.get("registration_id") or "").strip()
            ev_type = (body.get("event_type") or "reception").lower()
            if ev_type not in EVENT_TYPES:
                ev_type = "reception"
            code, payload = checkin_guest(s["wedding_id"], raw_code, ev_type)
            return self._send_json(code, payload)

        if path == "/api/organiser/walk-in":
            s = self._require_auth("organiser")
            if not s:
                return
            code, payload = add_walk_in(s["wedding_id"], body)
            return self._send_json(code, payload)

        if path == "/api/organiser/emergencies/approve":
            s = self._require_auth("organiser")
            if not s:
                return
            code, payload = decide_emergency(s["wedding_id"], body, "Approved")
            return self._send_json(code, payload)

        if path == "/api/organiser/emergencies/reject":
            s = self._require_auth("organiser")
            if not s:
                return
            code, payload = decide_emergency(s["wedding_id"], body, "Rejected")
            return self._send_json(code, payload)

        if path == "/api/organiser/tables/condition":
            s = self._require_auth("organiser")
            if not s:
                return
            table_id = str(body.get("table_id") or "").strip()
            cond = (body.get("condition_status") or "").strip()
            note = (body.get("condition_note") or "").strip()
            if not table_id:
                return self._send_json(400, {"error": "Valid table ID is required."})
            code, payload = set_table_condition(s["wedding_id"], table_id, cond, note)
            return self._send_json(code, payload)

        if path == "/api/organiser/damage-alerts/approve":
            s = self._require_auth("organiser")
            if not s:
                return
            alert_id = str(body.get("alert_id") or "").strip()
            if not alert_id:
                return self._send_json(400, {"error": "Valid alert ID required."})
            code, payload = approve_damage_plan(s["wedding_id"], alert_id)
            return self._send_json(code, payload)

        if path == "/api/gifts":
            s = self._require_auth("organiser")
            if not s:
                return
            filename = None
            img_data = body.get("image_data") or ""
            if img_data:
                filename, ierr = _save_base64_image(img_data)
                if ierr:
                    return self._send_json(400, {"error": ierr})
            code, payload = create_gift(s["wedding_id"], body, image_filename=filename)
            return self._send_json(code, payload)

        if path == "/api/announcements":
            s = self._require_auth("organiser")
            if not s:
                return
            code, payload = create_announcement(s["wedding_id"], body)
            return self._send_json(code, payload)

        return self._send_json(404, {"error": "API endpoint not found."})

    # ---------- PUT / PATCH / DELETE ----------
    def _api_put(self, path: str):
        body, err = self._read_json()
        if err:
            return self._send_json(400, {"error": err})

        if path == "/api/organiser/wedding":
            s = self._require_auth("organiser")
            if not s:
                return
            return self._send_json(200, {"wedding": update_wedding(s["wedding_id"], body)})

        m = re.match(r"^/api/gifts/([A-Za-z0-9_\-]+)$", path)
        if m and SAFE_ID_RE.match(m.group(1)):
            s = self._require_auth("organiser")
            if not s:
                return
            new_fname = None
            img_data = body.get("image_data")
            if img_data and not body.get("remove_image"):
                new_fname, ierr = _save_base64_image(img_data)
                if ierr:
                    return self._send_json(400, {"error": ierr})
            code, payload = update_gift(
                s["wedding_id"],
                m.group(1),
                body,
                new_image_filename=new_fname,
                remove_image=bool(body.get("remove_image")),
            )
            return self._send_json(code, payload)

        return self._send_json(404, {"error": "API endpoint not found."})

    def _api_patch(self, path: str):
        body, err = self._read_json()
        if err:
            return self._send_json(400, {"error": err})
        m = re.match(r"^/api/organiser/guests/([A-Za-z0-9_\-]+)$", path)
        if m and SAFE_ID_RE.match(m.group(1)):
            s = self._require_auth("organiser")
            if not s:
                return
            code, payload = update_guest(s["wedding_id"], m.group(1), body)
            return self._send_json(code, payload)
        return self._send_json(404, {"error": "API endpoint not found."})

    def _api_delete(self, path: str):
        m = re.match(r"^/api/gifts/([A-Za-z0-9_\-]+)$", path)
        if m and SAFE_ID_RE.match(m.group(1)):
            s = self._require_auth("organiser")
            if not s:
                return
            delete_gift(s["wedding_id"], m.group(1))
            return self._send_json(200, {"ok": True})
        m = re.match(r"^/api/announcements/([A-Za-z0-9_\-]+)$", path)
        if m and SAFE_ID_RE.match(m.group(1)):
            s = self._require_auth("organiser")
            if not s:
                return
            delete_announcement(s["wedding_id"], m.group(1))
            return self._send_json(200, {"ok": True})
        return self._send_json(404, {"error": "API endpoint not found."})


def run_server(host: str = HOST, port: int = PORT) -> None:
    try:
        init_firebase()
        mode = "EMULATOR" if FIREBASE_USE_EMULATOR else "LIVE"
        print(f"[WedWise AI] Firebase Admin SDK initialized ({mode} mode).")
        if SEED_DEMO_DATA:
            seed_demo_data_firestore()
            print("[WedWise AI] Demo wedding check complete.")
    except FirebaseConfigError as exc:
        print(f"[WedWise AI WARNING] Firebase is NOT configured yet: {exc}")
        print("[WedWise AI WARNING] API routes requiring Firebase will return 503 until .env is configured.")

    server = ThreadingHTTPServer((host, port), WedWiseHandler)
    print(f"WedWise AI running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down WedWise AI...")
        server.server_close()


if __name__ == "__main__":
    run_server()
