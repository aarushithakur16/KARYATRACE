"""Comprehensive Phase 1 edge-case, security, and tamper-detection tests."""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

TEST_DIR = Path(__file__).resolve().parent
TEST_DB = TEST_DIR / "test_phase1_edge.db"
TEST_UPLOADS = TEST_DIR / "test_phase1_edge_uploads"

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["UPLOAD_DIR"] = str(TEST_UPLOADS)
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["SECRET_KEY"] = "test_secret_key_for_karyatrace_edge_1234567890"

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuditLog, Challan  # noqa: E402


@pytest.fixture(scope="module")
def client():
    if TEST_DB.exists():
        TEST_DB.unlink()
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if TEST_DB.exists():
        TEST_DB.unlink()
    if TEST_UPLOADS.exists():
        for p in TEST_UPLOADS.iterdir():
            p.unlink()
        TEST_UPLOADS.rmdir()


def test_phase1_edge_cases_and_security(client: TestClient):
    # 1. Unauthorized access without token -> 401
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/search?q=KT").status_code == 401

    # Register Admin & create Staff user
    reg = client.post(
        "/api/auth/register",
        json={
            "workshop_name": "Edge Case Foundry",
            "city": "Pune",
            "full_name": "Admin User",
            "email": "admin@edge.in",
            "password": "AdminPassword123!",
        },
    )
    assert reg.status_code == 201
    admin_hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    staff_create = client.post(
        "/api/auth/users",
        headers=admin_hdr,
        json={
            "full_name": "Staff User",
            "email": "staff@edge.in",
            "password": "StaffPassword123!",
            "role": "staff",
        },
    )
    assert staff_create.status_code == 201
    staff_login = client.post(
        "/api/auth/login",
        json={"email": "staff@edge.in", "password": "StaffPassword123!"},
    )
    staff_hdr = {"Authorization": f"Bearer {staff_login.json()['access_token']}"}

    # Staff cannot update workshop tolerances -> 403
    assert (
        client.patch("/api/auth/workshop", headers=staff_hdr, json={"late_days_grace": 5}).status_code
        == 403
    )

    # Setup worker, material, conversion rule
    worker = client.post("/api/workers", headers=admin_hdr, json={"name": "Edge CNC"}).json()
    mat = client.post(
        "/api/materials",
        headers=admin_hdr,
        json={"code": "EDGE-ST", "name": "Edge Steel", "primary_unit": "kg", "standard_loss_pct": 2.0},
    ).json()
    rule = client.post(
        "/api/materials/conversion-rules",
        headers=admin_hdr,
        json={
            "material_id": mat["id"],
            "name": "Steel to Bolts",
            "process_type": "CNC",
            "input_unit": "kg",
            "output_unit": "pcs",
            "input_per_output_unit": 0.25,
            "expected_loss_pct": 2.0,
            "source_or_approval": "Approved Drawing Spec",
        },
    ).json()

    today = date.today()
    # Invalid negative quantity rejected -> 422
    bad_ch = client.post(
        "/api/challans",
        headers=admin_hdr,
        json={
            "worker_id": worker["id"],
            "process_type": "CNC",
            "dispatch_date": today.isoformat(),
            "expected_return_date": (today + timedelta(days=5)).isoformat(),
            "items": [{"material_id": mat["id"], "dispatched_qty": -10.0, "unit": "kg"}],
        },
    )
    assert bad_ch.status_code == 422

    # Valid 100 kg challan
    ch = client.post(
        "/api/challans",
        headers=admin_hdr,
        json={
            "worker_id": worker["id"],
            "process_type": "CNC",
            "dispatch_date": today.isoformat(),
            "expected_return_date": (today + timedelta(days=5)).isoformat(),
            "items": [{"material_id": mat["id"], "conversion_rule_id": rule["id"], "dispatched_qty": 100.0, "unit": "kg"}],
        },
    ).json()
    ch_id = ch["id"]
    item_id = ch["items"][0]["id"]
    qr_token = ch["qr_token"]

    # Edit permitted challan details
    edit_res = client.patch(
        f"/api/challans/{ch_id}",
        headers=admin_hdr,
        json={"vehicle_number": "MH-12-AB-1234", "remarks": "Updated gate pass"},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["vehicle_number"] == "MH-12-AB-1234"

    # Negative quantity on QR return rejected -> 422
    neg_ret = client.post(
        f"/api/public/qr/{qr_token}/returns",
        json={"challan_item_id": item_id, "good_qty": -5.0},
    )
    assert neg_ret.status_code == 422

    # Duplicate QR submission prevented via idempotency_key
    r1 = client.post(
        f"/api/public/qr/{qr_token}/returns",
        json={
            "challan_item_id": item_id,
            "good_qty": 20.0,
            "good_output_qty": 80,
            "idempotency_key": "dup-key-001",
        },
    )
    assert r1.status_code == 201
    r2 = client.post(
        f"/api/public/qr/{qr_token}/returns",
        json={
            "challan_item_id": item_id,
            "good_qty": 20.0,
            "good_output_qty": 80,
            "idempotency_key": "dup-key-001",
        },
    )
    assert r2.status_code == 201
    assert r2.json()["reconciliation"]["totals"]["good"] == 20.0  # Not 40.0!

    # Second partial return with incorrect conversion (40 pcs * 0.25 = 10 kg, but 30 kg recorded -> incorrect_conversion)
    r3 = client.post(
        f"/api/public/qr/{qr_token}/returns",
        json={
            "challan_item_id": item_id,
            "good_qty": 30.0,
            "good_output_qty": 40,
            "process_loss_qty": 12.0,  # also triggers excess_process_loss
        },
    )
    assert r3.status_code == 201
    totals = r3.json()["reconciliation"]["totals"]
    assert totals["good"] == 50.0
    assert totals["process_loss"] == 12.0
    assert totals["pending"] == 38.0
    assert totals["balanced"] is True

    disputes = client.get("/api/disputes", headers=admin_hdr).json()
    d_types = {d["dispute_type"] for d in disputes}
    assert "incorrect_conversion" in d_types
    assert "excess_process_loss" in d_types

    # Staff cannot finalize dispute -> 403; Admin can resolve/reject -> 200
    d_id = disputes[0]["id"]
    assert (
        client.patch(
            f"/api/disputes/{d_id}",
            headers=staff_hdr,
            json={"status": "resolved", "resolution_note": "Trying as staff"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/disputes/{d_id}",
            headers=admin_hdr,
            json={"status": "resolved", "resolution_note": "Verified with CNC supervisor"},
        ).status_code
        == 200
    )

    # Global search & Notifications & Challan Register report
    assert client.get("/api/notifications").status_code == 401

    srch = client.get(f"/api/search?q={ch['challan_number']}", headers=admin_hdr)
    assert srch.status_code == 200
    assert len(srch.json()["challans"]) == 1

    notifs = client.get("/api/notifications", headers=admin_hdr)
    assert notifs.status_code == 200
    notif_data = notifs.json()
    assert notif_data["count"] >= 1
    assert any(n["type"] in ("dispute_flagged", "worker_return_submitted", "delayed_challan") for n in notif_data["notifications"])

    # Staff from same workshop can view notifications; another workshop's user sees 0 of these
    assert client.get("/api/notifications", headers=staff_hdr).status_code == 200
    other_reg = client.post(
        "/api/auth/register",
        json={
            "workshop_name": "Isolated Workshop",
            "full_name": "Other Admin",
            "email": "other@isolated.in",
            "password": "OtherPassword123!",
        },
    )
    other_hdr = {"Authorization": f"Bearer {other_reg.json()['access_token']}"}
    other_notifs = client.get("/api/notifications", headers=other_hdr).json()
    assert other_notifs["count"] == 0

    reg_rep = client.get("/api/reports/challan_register", headers=admin_hdr)
    assert reg_rep.status_code == 200
    assert reg_rep.json()["metadata"]["row_count"] >= 1

    # Expired QR token -> 410 Gone
    with SessionLocal() as db:
        db_ch = db.query(Challan).filter(Challan.id == ch_id).first()
        db_ch.qr_expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()
    exp_res = client.get(f"/api/public/qr/{qr_token}")
    assert exp_res.status_code == 410

    # Revoked QR token -> 410 Gone
    with SessionLocal() as db:
        db_ch = db.query(Challan).filter(Challan.id == ch_id).first()
        db_ch.qr_expires_at = datetime.now(timezone.utc) + timedelta(days=30)
        db_ch.qr_token_active = False
        db.commit()
    rev_res = client.get(f"/api/public/qr/{qr_token}")
    assert rev_res.status_code == 410

    # Audit hash chain verification detects tampering when a DB record is altered
    assert client.get("/api/audit/verify", headers=admin_hdr).json()["valid"] is True
    with SessionLocal() as db:
        first_log = db.query(AuditLog).order_by(AuditLog.sequence_number.asc()).first()
        first_log.actor_name = "TAMPERED_ACTOR"
        db.commit()
    tamper_check = client.get("/api/audit/verify", headers=admin_hdr).json()
    assert tamper_check["valid"] is False
    assert len(tamper_check["broken_entries"]) >= 1
