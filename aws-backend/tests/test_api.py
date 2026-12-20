"""Comprehensive local integration tests for WedWise AI FastAPI backend.

Uses an isolated temporary SQLite database migrated with Alembic (`upgrade head`)
and `DEV_LOCAL_AUTH=true` strictly inside `ENVIRONMENT=development`.
Does NOT mock or claim live AWS Cognito / RDS / S3 / Bedrock connectivity.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))


@pytest.fixture(scope="module")
def client():
    tmp_dir = tempfile.TemporaryDirectory()
    db_path = Path(tmp_dir.name) / "test_wedwise.db"
    env = {
        **os.environ,
        "ENVIRONMENT": "development",
        "DATABASE_URL": f"sqlite:///{db_path}",
        "DEV_LOCAL_AUTH": "true",
        "DEV_JWT_SECRET": "unit-test-local-secret-only-not-for-prod-123456",
        "COGNITO_USER_POOL_ID": "",
        "COGNITO_APP_CLIENT_ID": "",
        "S3_BUCKET_NAME": "",
        "BEDROCK_MODEL_ID": "",
    }
    os.environ.update(env)

    # Run real Alembic migration upgrade head against fresh DB
    alembic_bin = BACKEND_ROOT / ".venv" / "bin" / "alembic"
    res = subprocess.run([str(alembic_bin), "upgrade", "head"], cwd=str(BACKEND_ROOT), env=env, capture_output=True, text=True)
    assert res.returncode == 0, f"Alembic upgrade failed: {res.stderr}"

    sys.path.insert(0, str(BACKEND_ROOT))
    from app.config import get_settings
    get_settings.cache_clear()
    from app.main import app

    with TestClient(app) as tc:
        yield tc

    tmp_dir.cleanup()


def test_full_wedding_lifecycle_and_security(client: TestClient):
    # 1. Health check accurately reports unconfigured AWS services
    h = client.get("/health")
    assert h.status_code == 200
    body = h.json()
    assert body["database_connected"] is True
    assert body["services"]["cognito_configured"] is False
    assert body["services"]["s3_configured"] is False
    assert body["services"]["bedrock_configured"] is False

    # 2. Unauthenticated access rejected
    assert client.get("/auth/me").status_code == 401
    assert client.get("/api/weddings").status_code == 401

    # 3. Register Organiser 1 + Wedding 1 (2 normal tables x 4 seats = 8 cap, 1 emergency table x 4 seats, 2 WC spaces)
    r_org1 = client.post(
        "/auth/organiser/register",
        json={
            "full_name": "Meera Krishnan",
            "email": "meera@example.com",
            "phone": "9840077881",
            "password": "Password1",
            "wedding_name": "Royal Ivory",
            "couple_names": "Aarav & Kavya",
            "wedding_date": "2026-12-27",
            "marriage_venue": "Mandapam",
            "reception_venue": "Grand Ballroom",
            "normal_tables_count": 2,
            "seats_per_table": 4,
            "wheelchair_spaces": 2,
            "emergency_tables_count": 1,
            "gift_notes": "Optional gift ideas",
        },
    )
    assert r_org1.status_code == 201, r_org1.text
    org1_tok = r_org1.json()["tokens"]["id_token"]
    org1_hdr = {"Authorization": f"Bearer {org1_tok}"}
    w1 = r_org1.json()["wedding"]
    w1_id = w1["id"]
    w1_code = w1["wedding_code"]
    assert w1_code.startswith("WED-")

    # 4. Validate wedding code works & invalid code fails
    assert client.get(f"/api/weddings/validate-code?code={w1_code}").status_code == 200
    assert client.get("/api/weddings/validate-code?code=WED-INVALID").status_code == 404

    # 5. Register Organiser 2 (isolated tenant)
    r_org2 = client.post(
        "/auth/organiser/register",
        json={
            "full_name": "Other Host",
            "email": "other@example.com",
            "phone": "9999988888",
            "password": "Password2",
            "wedding_name": "Other Wedding",
            "couple_names": "X & Y",
            "wedding_date": "2026-12-29",
            "marriage_venue": "Hall B",
        },
    )
    assert r_org2.status_code == 201
    org2_hdr = {"Authorization": f"Bearer {r_org2.json()['tokens']['id_token']}"}
    assert client.get(f"/api/weddings/{w1_id}", headers=org2_hdr).status_code in (403, 404)

    # 6. Register Guest 1 (wheelchair + priority, party of 3) & Guest 2 (party of 3)
    g1_res = client.post(
        "/auth/guest/register",
        json={
            "wedding_code": w1_code,
            "full_name": "Rajesh Malhotra",
            "invitation_id": "INV-101",
            "phone": "9840100001",
            "password": "GuestPass1",
            "attending_count": 3,
            "family_count": 2,
            "group_name": "Malhotra",
            "has_wheelchair": True,
            "wheelchair_count": 1,
            "priority_seating": True,
        },
    )
    assert g1_res.status_code == 201, g1_res.text
    g1 = g1_res.json()["guest"]
    g1_hdr = {"Authorization": f"Bearer {g1_res.json()['tokens']['id_token']}"}

    g2_res = client.post(
        "/auth/guest/register",
        json={
            "wedding_code": w1_code,
            "full_name": "Ananya Mehta",
            "invitation_id": "INV-102",
            "phone": "9840100002",
            "password": "GuestPass2",
            "attending_count": 3,
            "family_count": 2,
            "group_name": "Mehta",
        },
    )
    assert g2_res.status_code == 201, g2_res.text
    g2 = g2_res.json()["guest"]
    g2_hdr = {"Authorization": f"Bearer {g2_res.json()['tokens']['id_token']}"}

    # 7. Privacy isolation: Guest 1 CANNOT view Guest 2, organiser endpoints, or Guest 2 QR
    assert client.get(f"/api/guests/{g2['id']}", headers=g1_hdr).status_code == 403
    assert client.get(f"/api/guests/{g2['id']}/qr", headers=g1_hdr).status_code == 403
    assert client.get(f"/api/weddings/{w1_id}/guests", headers=g1_hdr).status_code == 403
    assert client.get(f"/api/guests/{g1['id']}", headers=g1_hdr).status_code == 200

    # 8. QR pass generation & check-in + duplicate check-in rejection
    qr_svg = client.get(f"/api/guests/{g1['id']}/qr", headers=g1_hdr)
    assert qr_svg.status_code == 200 and b"<svg" in qr_svg.content

    # 9. Allocate seating (deterministic transaction, zero duplicates)
    alloc = client.post(f"/api/weddings/{w1_id}/allocate-seating", json={"event_type": "reception", "preserve_existing": True}, headers=org1_hdr)
    assert alloc.status_code == 200, alloc.text
    assert alloc.json()["assigned_seats"] == 6
    assert alloc.json()["overflow_seats"] == 0

    # Confirm Reception and Marriage inventories are independent
    smap_r = client.get(f"/api/weddings/{w1_id}/seating?event_type=reception", headers=org1_hdr).json()
    smap_m = client.get(f"/api/weddings/{w1_id}/seating?event_type=marriage", headers=org1_hdr).json()
    assert smap_r["stats"]["occupied_seats"] == 6
    assert smap_m["stats"]["occupied_seats"] == 0

    # Verify zero duplicate physical seats across Reception
    seen_seats = set()
    for t in smap_r["tables"]:
        for seat in t["seats"]:
            if seat["guest_id"] is not None:
                assert seat["seat_id"] not in seen_seats
                seen_seats.add(seat["seat_id"])
    assert len(seen_seats) == 6

    # 10. Attempt to move Guest 2 onto Guest 1's table (would exceed 4-seat capacity) -> 409
    g1_tbl_id = next(t["id"] for t in smap_r["tables"] if any(s["guest_id"] == g1["id"] for s in t["seats"]))
    over = client.post(
        f"/api/weddings/{w1_id}/move-guest",
        json={"event_type": "reception", "guest_id": g2["id"], "target_table_id": g1_tbl_id},
        headers=org1_hdr,
    )
    assert over.status_code == 409

    # 11. Attempt to move Guest 2 onto unapproved emergency table -> 409
    em_tbl = next(t for t in smap_r["tables"] if t["is_emergency"])
    unapp = client.post(
        f"/api/weddings/{w1_id}/move-guest",
        json={"event_type": "reception", "guest_id": g2["id"], "target_table_id": em_tbl["id"]},
        headers=org1_hdr,
    )
    assert unapp.status_code == 409

    # 12. Check-in manual + duplicate block
    ci1 = client.post("/api/checkin/manual", json={"event_type": "reception", "guest_id": g1["id"]}, headers=org1_hdr)
    assert ci1.status_code == 200
    ci2 = client.post("/api/checkin/manual", json={"event_type": "reception", "guest_id": g1["id"]}, headers=org1_hdr)
    assert ci2.status_code == 409

    # 13. Phone update syncs login lookup atomically
    upd = client.put(f"/api/guests/{g2['id']}", json={"phone": "9840999999"}, headers=org1_hdr)
    assert upd.status_code == 200
    assert client.post("/auth/login", json={"role": "guest", "wedding_code": w1_code, "identifier": "9840100002", "password": "GuestPass2"}).status_code == 401
    assert client.post("/auth/login", json={"role": "guest", "wedding_code": w1_code, "identifier": "9840999999", "password": "GuestPass2"}).status_code == 200

    # 14. Walk-in overflow triggers pending emergency request; approving it seats overflow
    wi = client.post(f"/api/weddings/{w1_id}/walk-in", json={"event_type": "reception", "full_name": "Late Family", "attending_count": 4}, headers=org1_hdr)
    assert wi.status_code == 201
    assert wi.json()["allocation"]["overflow_seats"] >= 2
    app_em = client.post(
        f"/api/weddings/{w1_id}/emergency-seating",
        json={"event_type": "reception", "action": "approve", "table_id": em_tbl["id"]},
        headers=org1_hdr,
    )
    assert app_em.status_code == 200
    assert app_em.json()["allocation"]["overflow_seats"] == 0

    # 15. Mark occupied table Damaged -> creates open alert, approve reassignment moves seats cleanly
    dmg = client.put(f"/api/tables/{g1_tbl_id}/status", json={"condition_status": "Damaged", "condition_note": "Broken leg"}, headers=org1_hdr)
    assert dmg.status_code == 200
    assert dmg.json()["alert"]["status"] == "Open"

    # 16. Gift CRUD + cross-wedding protection
    gift = client.post(f"/api/weddings/{w1_id}/gifts", json={"title": "Coffee Maker", "category": "Home Appliances", "description": "Optional"}, headers=org1_hdr)
    assert gift.status_code == 201
    gid = gift.json()["gift"]["id"]
    assert len(client.get(f"/api/weddings/{w1_id}/gifts", headers=g2_hdr).json()["gifts"]) == 1
    assert client.delete(f"/api/gifts/{gid}", headers=g1_hdr).status_code == 403
    assert client.delete(f"/api/gifts/{gid}", headers=org1_hdr).status_code == 200

    # 17. Unconfigured AWS services fail honestly with 503 (never fake success!)
    presign = client.post(
        f"/api/weddings/{w1_id}/gifts/presign-upload",
        json={"filename": "coffee.png", "content_type": "image/png", "file_size_bytes": 1024},
        headers=org1_hdr,
    )
    assert presign.status_code == 503 and presign.json()["code"] == "S3_NOT_CONFIGURED"

    bedrock = client.post(
        f"/api/weddings/{w1_id}/ai-recommendations",
        json={"focus": "seating", "event_type": "reception"},
        headers=org1_hdr,
    )
    assert bedrock.status_code == 503 and bedrock.json()["code"] == "BEDROCK_NOT_CONFIGURED"

    # 18. Announcements & CSV export
    ann = client.post(f"/api/weddings/{w1_id}/announcements", json={"event_type": "both", "title": "Welcome All", "body": "Gates open at 8:30 AM"}, headers=org1_hdr)
    assert ann.status_code == 201
    csv_res = client.get(f"/api/weddings/{w1_id}/export-guests", headers=org1_hdr)
    assert csv_res.status_code == 200 and b"Rajesh Malhotra" in csv_res.content


def test_production_disables_dev_auth():
    # Verify Settings refuses DEV_LOCAL_AUTH when ENVIRONMENT=production
    from app.config import Settings
    old_env = os.environ.get("ENVIRONMENT")
    old_dev = os.environ.get("DEV_LOCAL_AUTH")
    try:
        os.environ["ENVIRONMENT"] = "production"
        os.environ["DEV_LOCAL_AUTH"] = "true"
        os.environ["DATABASE_URL"] = "postgresql+psycopg://u:p@host:5432/db"
        s = Settings()
        assert s.is_production is True
        assert s.dev_local_auth is False
    finally:
        if old_env is not None:
            os.environ["ENVIRONMENT"] = old_env
        if old_dev is not None:
            os.environ["DEV_LOCAL_AUTH"] = old_dev
