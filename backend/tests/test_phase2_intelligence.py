"""Phase 2 AI & Advanced Manufacturing Intelligence test suite."""

from __future__ import annotations

import io
import os
from datetime import date, timedelta
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

TEST_DIR = Path(__file__).resolve().parent
TEST_DB = TEST_DIR / "test_phase2.db"
TEST_UPLOADS = TEST_DIR / "test_phase2_uploads"

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["UPLOAD_DIR"] = str(TEST_UPLOADS)
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["SECRET_KEY"] = "test_secret_key_for_karyatrace_phase2_1234567890"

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


def _make_synthetic_parts_png(count: int = 4) -> bytes:
    """Create a clean light-background image with dark steel circular parts for OpenCV."""
    img = np.full((320, 480, 3), 245, dtype=np.uint8)
    for idx in range(count):
        cx = 75 + (idx % 4) * 105
        cy = 150
        cv2.circle(img, (cx, cy), 28, (55, 62, 58), -1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_phase2_intelligence_modules(client: TestClient):
    # Register workshop & login
    reg = client.post(
        "/api/auth/register",
        json={
            "workshop_name": "Phase2 Precision Works",
            "city": "Pune",
            "state": "Maharashtra",
            "full_name": "Ananya Joshi",
            "email": "ananya@phase2works.in",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Setup worker, material (with INR unit cost), batch, and challan
    worker = client.post(
        "/api/workers",
        headers=headers,
        json={"name": "Shree CNC", "contact_person": "Mahesh", "city": "Pune"},
    ).json()

    mat = client.post(
        "/api/materials",
        headers=headers,
        json={
            "code": "EN8-P2",
            "name": "EN8 Steel Bar",
            "primary_unit": "kg",
            "standard_loss_pct": 2.0,
            "unit_cost_inr": 100.0,
        },
    ).json()

    batch = client.post(
        "/api/materials/batches",
        headers=headers,
        json={
            "material_id": mat["id"],
            "batch_number": "P2-MASTER-01",
            "quantity_received": 500.0,
        },
    ).json()

    # 1. Material Genealogy: Split & Merge
    split1 = client.post(
        "/api/ai/genealogy/split",
        headers=headers,
        json={
            "parent_batch_id": batch["id"],
            "child_batch_number": "P2-CUT-A",
            "quantity": 100.0,
            "stage": "cutting",
            "owner_type": "job_worker",
            "owner_name": "Shree CNC",
        },
    )
    assert split1.status_code == 201, split1.text
    cut_a_id = split1.json()["child"]["id"]

    split2 = client.post(
        "/api/ai/genealogy/split",
        headers=headers,
        json={
            "parent_batch_id": batch["id"],
            "child_batch_number": "P2-CUT-B",
            "quantity": 80.0,
            "stage": "cutting",
            "owner_type": "job_worker",
            "owner_name": "Shree CNC",
        },
    )
    assert split2.status_code == 201
    cut_b_id = split2.json()["child"]["id"]

    merged = client.post(
        "/api/ai/genealogy/merge",
        headers=headers,
        json={
            "sources": [
                {"batch_id": cut_a_id, "quantity": 60.0},
                {"batch_id": cut_b_id, "quantity": 40.0},
            ],
            "merged_batch_number": "P2-FIN-LOT",
            "stage": "finished",
            "owner_type": "workshop",
            "owner_name": "Phase2 Precision Works",
        },
    )
    assert merged.status_code == 201, merged.text
    assert merged.json()["merged"]["quantity_received"] == 100.0

    graph = client.get("/api/ai/genealogy", headers=headers)
    assert graph.status_code == 200
    assert len(graph.json()["nodes"]) == 4
    assert len(graph.json()["edges"]) == 4

    # 2. Create overdue challan with receipt mismatch to test Prediction, Working Capital & Explainable Dispute
    today = date.today()
    ch = client.post(
        "/api/challans",
        headers=headers,
        json={
            "worker_id": worker["id"],
            "process_type": "CNC Machining",
            "dispatch_date": (today - timedelta(days=8)).isoformat(),
            "expected_return_date": (today - timedelta(days=2)).isoformat(),
            "items": [{"material_id": mat["id"], "batch_id": cut_a_id, "dispatched_qty": 40.0, "unit": "kg"}],
        },
    ).json()

    # Worker confirms short receipt (32 kg vs 40 kg) -> triggers worker_receipt_mismatch dispute
    client.post(
        f"/api/public/qr/{ch['qr_token']}/confirm",
        json={
            "confirmed_by": "Mahesh",
            "items": [{"challan_item_id": ch["items"][0]["id"], "received_qty": 32.0, "mismatch_reason": "Short 8 kg"}],
        },
    )

    # 3. Computer Vision Verification
    png_bytes = _make_synthetic_parts_png(4)
    cv_res = client.post(
        "/api/ai/vision/verify",
        headers=headers,
        data={"challan_id": str(ch["id"]), "material_category": "bolts_fasteners", "reported_qty": "12"},
        files={"file": ("parts.png", io.BytesIO(png_bytes), "image/png")},
    )
    assert cv_res.status_code == 201, cv_res.text
    cv_data = cv_res.json()
    assert cv_data["detected_count"] == 4
    assert cv_data["confidence_score"] > 0.4
    assert cv_data["detection_mode"] == "opencv_contour_demo"
    assert cv_data["mismatch_flagged"] is True

    # Confirm human review
    conf_cv = client.post(f"/api/ai/vision/verifications/{cv_data['id']}/confirm", headers=headers)
    assert conf_cv.status_code == 200
    assert conf_cv.json()["human_confirmed"] is True

    # 4. Predictive Delay Prediction
    pred_res = client.get("/api/ai/predictions/delays?persist=true", headers=headers)
    assert pred_res.status_code == 200
    pred_data = pred_res.json()
    assert pred_data["model_info"]["is_synthetic_model"] is True
    assert pred_data["summary"]["evaluated_jobs"] >= 1
    assert pred_data["predictions"][0]["delay_risk_category"] == "high"

    # 5. Explainable Dispute Resolution + PDF report
    disputes = client.get("/api/disputes", headers=headers).json()
    assert len(disputes) >= 1
    dispute_id = disputes[0]["id"]

    exp_res = client.get(f"/api/ai/disputes/{dispute_id}/explain", headers=headers)
    assert exp_res.status_code == 200
    exp_data = exp_res.json()
    assert exp_data["engine_used"] in ("rule_based", "llm_assisted")
    assert len(exp_data["possible_causes"]) >= 1

    pdf_res = client.get(f"/api/ai/disputes/{dispute_id}/report", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")

    # 6. Working Capital Risk Intelligence (40 kg * INR 100 = INR 4,000 outside)
    wc_res = client.get("/api/ai/working-capital", headers=headers)
    assert wc_res.status_code == 200
    wc_kpis = wc_res.json()["kpis"]
    assert wc_kpis["total_dispatched_inr"] == 4000.0
    assert wc_kpis["material_outside_inr"] == 4000.0

    # 7. Unified AI Overview
    ov_res = client.get("/api/ai/overview", headers=headers)
    assert ov_res.status_code == 200
    assert ov_res.json()["discrepancies_detected"] == 1
    assert ov_res.json()["jobs_at_risk"] >= 1
