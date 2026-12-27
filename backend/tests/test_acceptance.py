"""End-to-end acceptance test & deterministic reconciliation tests for KaryaTrace."""

from __future__ import annotations

import io
import os
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated test DB and uploads before importing app
TEST_DIR = Path(__file__).resolve().parent
TEST_DB = TEST_DIR / "test_karyatrace.db"
TEST_UPLOADS = TEST_DIR / "test_uploads"

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["UPLOAD_DIR"] = str(TEST_UPLOADS)
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["SECRET_KEY"] = "test_secret_key_for_karyatrace_suite_1234567890"

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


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


def test_full_acceptance_workflow(client: TestClient):
    # 1. Principal registers and logs in
    reg_res = client.post(
        "/api/auth/register",
        json={
            "workshop_name": "KaryaTrace Test Foundry",
            "city": "Pune",
            "state": "Maharashtra",
            "full_name": "Vikram Kulkarni",
            "email": "vikram@testfoundry.in",
            "password": "StrongPassword123!",
        },
    )
    assert reg_res.status_code == 201, reg_res.text
    login_res = client.post(
        "/api/auth/login",
        json={"email": "vikram@testfoundry.in", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Creates a job worker
    worker_res = client.post(
        "/api/workers",
        headers=headers,
        json={
            "name": "Precision CNC Job Works",
            "contact_person": "Rameshwar",
            "phone": "+91 98111 22334",
            "city": "Pune",
            "capabilities": "CNC Machining, Threading",
        },
    )
    assert worker_res.status_code == 201
    worker_id = worker_res.json()["id"]

    # 3. Registers raw material + conversion rule (160 bolts = 36.8 kg -> 0.23 kg/pc)
    mat_res = client.post(
        "/api/materials",
        headers=headers,
        json={
            "code": "EN8-TEST",
            "name": "EN8 Steel Bar",
            "category": "Ferrous",
            "primary_unit": "kg",
            "standard_loss_pct": 2.0,
        },
    )
    assert mat_res.status_code == 201
    material_id = mat_res.json()["id"]

    rule_res = client.post(
        "/api/materials/conversion-rules",
        headers=headers,
        json={
            "material_id": material_id,
            "name": "EN8 Steel to Bolts",
            "process_type": "CNC Machining",
            "input_unit": "kg",
            "output_unit": "pcs",
            "input_per_output_unit": 0.23,
            "expected_loss_pct": 2.0,
        },
    )
    assert rule_res.status_code == 201
    rule_id = rule_res.json()["id"]

    # 4. Creates a challan for 100 kg steel & 5. Generates QR code
    today = date.today()
    challan_res = client.post(
        "/api/challans",
        headers=headers,
        json={
            "worker_id": worker_id,
            "process_type": "CNC Machining",
            "dispatch_date": today.isoformat(),
            "expected_return_date": (today + timedelta(days=5)).isoformat(),
            "items": [
                {
                    "material_id": material_id,
                    "batch_number": "BATCH-100",
                    "conversion_rule_id": rule_id,
                    "dispatched_qty": 100.0,
                    "unit": "kg",
                }
            ],
        },
    )
    assert challan_res.status_code == 201, challan_res.text
    challan_data = challan_res.json()
    challan_id = challan_data["id"]
    item_id = challan_data["items"][0]["id"]
    qr_token = challan_data["qr_token"]
    assert challan_data["qr_image_data_url"].startswith("data:image/png;base64,")

    qr_png = client.get(f"/api/challans/{challan_id}/qr.png", headers=headers)
    assert qr_png.status_code == 200
    assert qr_png.headers["content-type"] == "image/png"

    # 6. Worker opens QR link without logging in
    pub_res = client.get(f"/api/public/qr/{qr_token}")
    assert pub_res.status_code == 200
    assert pub_res.json()["challan_number"] == challan_data["challan_number"]

    # 7. Worker confirms received quantity (100 kg)
    conf_res = client.post(
        f"/api/public/qr/{qr_token}/confirm",
        json={
            "confirmed_by": "Rameshwar",
            "note": "Received 100 kg intact.",
            "items": [{"challan_item_id": item_id, "received_qty": 100.0}],
        },
    )
    assert conf_res.status_code == 200

    # 8. Worker submits partial return matching prompt example:
    # 160 bolts weighing 36.8 kg, 3.2 kg scrap, 2 kg rework -> 58 kg pending
    ret_res = client.post(
        f"/api/public/qr/{qr_token}/returns",
        json={
            "challan_item_id": item_id,
            "good_qty": 36.8,
            "good_output_qty": 160,
            "rework_qty": 2.0,
            "scrap_qty": 3.2,
            "process_loss_qty": 0.0,
            "submitted_by_name": "Rameshwar",
            "notes": "Lot 1 bolts dispatched.",
        },
    )
    assert ret_res.status_code == 201, ret_res.text

    # 9. System calculates good, rework, scrap, process_loss, pending accurately
    totals = ret_res.json()["reconciliation"]["totals"]
    assert totals["dispatched"] == 100.0
    assert totals["good"] == 36.8
    assert totals["rework"] == 2.0
    assert totals["scrap"] == 3.2
    assert totals["process_loss"] == 0.0
    assert totals["pending"] == 58.0
    assert totals["balanced"] is True

    # Verify rework transfer does not double-count
    xfer_res = client.post(
        "/api/reconciliation/rework-transfer",
        headers=headers,
        json={
            "challan_item_id": item_id,
            "qty": 2.0,
            "target_category": "good",
            "reason": "Re-threaded 2 kg bolts passed QC",
        },
    )
    assert xfer_res.status_code == 200
    xfer_totals = xfer_res.json()["reconciliation"]["totals"]
    assert xfer_totals["rework"] == 0.0
    assert xfer_totals["good"] == 38.8
    assert xfer_totals["pending"] == 58.0
    assert xfer_totals["balanced"] is True

    # 10. Abnormal discrepancy triggers a dispute (excess process loss: 15 kg = 15% >> 2% + 3%)
    dispute_ret = client.post(
        f"/api/public/qr/{qr_token}/returns",
        json={
            "challan_item_id": item_id,
            "good_qty": 43.0,
            "rework_qty": 0.0,
            "scrap_qty": 0.0,
            "process_loss_qty": 15.0,
            "submitted_by_name": "Rameshwar",
            "notes": "Final lot with unexpected furnace scaling loss.",
        },
    )
    assert dispute_ret.status_code == 201
    assert dispute_ret.json()["disputes_flagged"] >= 1
    assert dispute_ret.json()["status"] == "disputed"

    disputes_list = client.get("/api/disputes", headers=headers)
    assert disputes_list.status_code == 200
    assert any(d["dispute_type"] == "excess_process_loss" for d in disputes_list.json())

    # 11. Worker uploads photo evidence, Principal views evidence and hash-chained audit history
    fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    ev_res = client.post(
        f"/api/public/qr/{qr_token}/evidence",
        data={"file_type": "return_image", "uploaded_by_name": "Rameshwar", "caption": "Weighbridge slip"},
        files={"file": ("slip.png", io.BytesIO(fake_png), "image/png")},
    )
    assert ev_res.status_code == 201

    ev_list = client.get("/api/evidence", headers=headers)
    assert ev_list.status_code == 200
    assert len(ev_list.json()) == 1

    audit_verify = client.get("/api/audit/verify", headers=headers)
    assert audit_verify.status_code == 200
    assert audit_verify.json()["valid"] is True
    assert audit_verify.json()["total_entries"] >= 6

    # 12. Principal downloads CSV & PDF reports
    csv_res = client.get("/api/reports/challan_history/export?format=csv", headers=headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert challan_data["challan_number"] in csv_res.text

    pdf_res = client.get("/api/reports/challan_history/export?format=pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")

    # Dashboard metrics are non-empty and live
    dash_res = client.get("/api/dashboard", headers=headers)
    assert dash_res.status_code == 200
    assert dash_res.json()["kpis"]["total_dispatched"] == 100.0
