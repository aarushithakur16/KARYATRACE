"""Phase 2 AI & Advanced Manufacturing Intelligence API Router."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.dispute_explainer import explain_dispute
from app.ai.genealogy import get_workshop_genealogy_graph, merge_batches, split_batch
from app.ai.prediction import predict_challan_delays
from app.ai.vision import SUPPORTED_CATEGORIES, analyze_material_image
from app.ai.working_capital import compute_working_capital_risk
from app.audit import append_audit_log
from app.auth import get_current_user
from app.database import get_db
from app.models import (
    BatchLineage,
    Challan,
    Dispute,
    EvidenceFile,
    MaterialBatch,
    MaterialVerification,
    User,
)
from app.reconciliation import compute_challan_reconciliation
from app.reports import render_pdf
from app.storage import get_storage, validate_and_save_upload

router = APIRouter(prefix="/api/ai", tags=["Phase 2: AI & Intelligence"])


# --- Request Schemas ---

class SplitBatchRequest(BaseModel):
    parent_batch_id: int
    child_batch_number: str = Field(..., min_length=2, max_length=80)
    quantity: float = Field(..., gt=0)
    stage: str = Field("cutting", min_length=2, max_length=40)
    owner_type: str = Field("job_worker", pattern="^(workshop|job_worker)$")
    owner_name: str = Field(..., min_length=2, max_length=160)
    operation_type: str = Field("split", pattern="^(split|process_transform)$")
    notes: Optional[str] = None


class MergeSourceItem(BaseModel):
    batch_id: int
    quantity: float = Field(..., gt=0)


class MergeBatchesRequest(BaseModel):
    sources: List[MergeSourceItem] = Field(..., min_length=2)
    merged_batch_number: str = Field(..., min_length=2, max_length=80)
    stage: str = Field("finished", min_length=2, max_length=40)
    owner_type: str = Field("workshop", pattern="^(workshop|job_worker)$")
    owner_name: str = Field(..., min_length=2, max_length=160)
    notes: Optional[str] = None


# --- 1. Unified AI Intelligence Overview ---

@router.get("/overview")
def get_intelligence_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wid = current_user.workshop_id
    verifications = (
        db.query(MaterialVerification)
        .filter(MaterialVerification.workshop_id == wid)
        .order_by(MaterialVerification.created_at.desc())
        .all()
    )
    predictions = predict_challan_delays(db, wid, persist_logs=False)
    capital = compute_working_capital_risk(db, wid)
    open_disputes = (
        db.query(Dispute)
        .filter(Dispute.workshop_id == wid, Dispute.status.in_(["open", "under_review"]))
        .count()
    )
    total_batches = db.query(MaterialBatch).filter(MaterialBatch.workshop_id == wid).count()
    lineage_links = db.query(BatchLineage).filter(BatchLineage.workshop_id == wid).count()

    # Pending physical material qty
    challans = (
        db.query(Challan)
        .filter(Challan.workshop_id == wid, Challan.status != "cancelled")
        .all()
    )
    pending_qty = round(sum(compute_challan_reconciliation(db, c)["totals"]["pending"] for c in challans), 2)

    return {
        "discrepancies_detected": sum(1 for v in verifications if v.mismatch_flagged),
        "jobs_at_risk": predictions["summary"]["high_risk"] + predictions["summary"]["moderate_risk"],
        "high_risk_jobs": predictions["summary"]["high_risk"],
        "material_outside_qty": pending_qty,
        "material_outside_inr": capital["kpis"]["material_outside_inr"],
        "disputes_requiring_review": open_disputes,
        "batch_count": total_batches,
        "lineage_links": lineage_links,
        "total_verifications": len(verifications),
        "recent_verifications": [
            {
                "id": v.id,
                "challan_id": v.challan_id,
                "material_category": v.material_category,
                "detected_count": v.detected_count,
                "reported_qty": v.reported_qty,
                "confidence_score": v.confidence_score,
                "mismatch_flagged": v.mismatch_flagged,
                "human_confirmed": v.human_confirmed,
                "detection_mode": v.detection_mode,
                "created_at": v.created_at.isoformat(),
            }
            for v in verifications[:5]
        ],
    }


# --- 2. Computer Vision Material Verification ---

@router.get("/vision/categories")
def list_vision_categories():
    return [{"key": k, "label": v} for k, v in SUPPORTED_CATEGORIES.items()]


@router.get("/vision/verifications")
def list_verifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(MaterialVerification)
        .filter(MaterialVerification.workshop_id == current_user.workshop_id)
        .order_by(MaterialVerification.created_at.desc())
        .all()
    )
    return [
        {
            "id": v.id,
            "challan_id": v.challan_id,
            "evidence_file_id": v.evidence_file_id,
            "annotated_filename": v.annotated_filename,
            "material_category": v.material_category,
            "reported_qty": v.reported_qty,
            "detected_count": v.detected_count,
            "confidence_score": v.confidence_score,
            "detection_mode": v.detection_mode,
            "model_name": v.model_name,
            "mismatch_flagged": v.mismatch_flagged,
            "summary": v.summary,
            "detections": json.loads(v.detections_json or "[]"),
            "human_confirmed": v.human_confirmed,
            "confirmed_at": v.confirmed_at.isoformat() if v.confirmed_at else None,
            "created_at": v.created_at.isoformat(),
        }
        for v in rows
    ]


@router.post("/vision/verify", status_code=status.HTTP_201_CREATED)
async def verify_material_photo(
    file: UploadFile = File(...),
    challan_id: Optional[int] = Form(None),
    challan_item_id: Optional[int] = Form(None),
    material_category: str = Form("bolts_fasteners"),
    reported_qty: Optional[float] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if challan_id:
        ch = (
            db.query(Challan)
            .filter(Challan.id == challan_id, Challan.workshop_id == current_user.workshop_id)
            .first()
        )
        if not ch:
            raise HTTPException(status_code=404, detail="Challan not found.")

    orig_name, stored_name, content_type, size_bytes, sha256_hex = await validate_and_save_upload(file)
    if content_type == "application/pdf":
        raise HTTPException(status_code=400, detail="Upload an image (JPEG, PNG, or WebP) for visual verification.")

    ev = EvidenceFile(
        workshop_id=current_user.workshop_id,
        challan_id=challan_id,
        file_type="return_image",
        original_filename=orig_name,
        stored_filename=stored_name,
        storage_backend="local",
        content_type=content_type,
        file_size_bytes=size_bytes,
        sha256_checksum=sha256_hex,
        uploaded_by_type="user",
        uploaded_by_name=current_user.full_name,
        caption="AI Material Verification Upload",
    )
    db.add(ev)
    db.flush()

    try:
        cv_result = analyze_material_image(
            stored_filename=stored_name,
            material_category=material_category,
            reported_qty=reported_qty,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    ver = MaterialVerification(
        workshop_id=current_user.workshop_id,
        challan_id=challan_id,
        challan_item_id=challan_item_id,
        evidence_file_id=ev.id,
        **cv_result,
    )
    db.add(ver)
    db.flush()

    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="ai_vision_verification",
        entity_type="material_verification",
        entity_id=ver.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={
            "evidence_file_id": ev.id,
            "detected_count": ver.detected_count,
            "reported_qty": ver.reported_qty,
            "confidence": ver.confidence_score,
            "mode": ver.detection_mode,
            "mismatch_flagged": ver.mismatch_flagged,
        },
    )
    db.commit()
    db.refresh(ver)

    return {
        "id": ver.id,
        "evidence_file_id": ver.evidence_file_id,
        "annotated_filename": ver.annotated_filename,
        "material_category": ver.material_category,
        "reported_qty": ver.reported_qty,
        "detected_count": ver.detected_count,
        "confidence_score": ver.confidence_score,
        "detection_mode": ver.detection_mode,
        "model_name": ver.model_name,
        "mismatch_flagged": ver.mismatch_flagged,
        "summary": ver.summary,
        "detections": json.loads(ver.detections_json),
        "human_confirmed": ver.human_confirmed,
        "created_at": ver.created_at.isoformat(),
    }


@router.post("/vision/verifications/{verification_id}/confirm")
def confirm_verification(
    verification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ver = (
        db.query(MaterialVerification)
        .filter(
            MaterialVerification.id == verification_id,
            MaterialVerification.workshop_id == current_user.workshop_id,
        )
        .first()
    )
    if not ver:
        raise HTTPException(status_code=404, detail="Verification record not found.")
    ver.human_confirmed = True
    ver.confirmed_by_id = current_user.id
    ver.confirmed_at = datetime.now(timezone.utc)
    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="ai_vision_human_confirmed",
        entity_type="material_verification",
        entity_id=ver.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={"detected_count": ver.detected_count, "reported_qty": ver.reported_qty},
    )
    db.commit()
    return {"message": "Verification confirmed by human reviewer.", "human_confirmed": True}


@router.get("/vision/verifications/{verification_id}/annotated")
def get_annotated_image(
    verification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ver = (
        db.query(MaterialVerification)
        .filter(
            MaterialVerification.id == verification_id,
            MaterialVerification.workshop_id == current_user.workshop_id,
        )
        .first()
    )
    if not ver or not ver.annotated_filename:
        raise HTTPException(status_code=404, detail="Annotated image not found.")
    path = get_storage().load_path(ver.annotated_filename)
    return FileResponse(path=str(path), media_type="image/jpeg")


# --- 3. Material Genealogy Engine ---

@router.get("/genealogy")
def get_genealogy(
    root_batch_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_workshop_genealogy_graph(db, current_user.workshop_id, root_batch_id)


@router.post("/genealogy/split", status_code=status.HTTP_201_CREATED)
def api_split_batch(
    payload: SplitBatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return split_batch(
        db,
        workshop_id=current_user.workshop_id,
        parent_batch_id=payload.parent_batch_id,
        child_batch_number=payload.child_batch_number,
        quantity=payload.quantity,
        stage=payload.stage,
        owner_type=payload.owner_type,
        owner_name=payload.owner_name,
        operation_type=payload.operation_type,
        notes=payload.notes,
        actor_id=current_user.id,
        actor_name=current_user.full_name,
    )


@router.post("/genealogy/merge", status_code=status.HTTP_201_CREATED)
def api_merge_batches(
    payload: MergeBatchesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return merge_batches(
        db,
        workshop_id=current_user.workshop_id,
        sources=[s.model_dump() for s in payload.sources],
        merged_batch_number=payload.merged_batch_number,
        stage=payload.stage,
        owner_type=payload.owner_type,
        owner_name=payload.owner_name,
        notes=payload.notes,
        actor_id=current_user.id,
        actor_name=current_user.full_name,
    )


# --- 4. Predictive Job Completion & Delay Prediction ---

@router.get("/predictions/delays")
def get_delay_predictions(
    persist: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return predict_challan_delays(db, current_user.workshop_id, persist_logs=persist)


# --- 5. Explainable Intelligent Dispute Resolution ---

@router.get("/disputes/{dispute_id}/explain")
def get_dispute_explanation(
    dispute_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return explain_dispute(db, current_user.workshop_id, dispute_id)


@router.get("/disputes/{dispute_id}/report")
def download_dispute_explanation_pdf(
    dispute_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exp = explain_dispute(db, current_user.workshop_id, dispute_id)
    headers = ["Field", "Detail"]
    rows = [
        ["Challan Number", exp["challan_number"]],
        ["Dispute Type", exp["dispute_type"].replace("_", " ").title()],
        ["Severity / Status", f"{exp['severity']} / {exp['status']}"],
        ["Divergence Stage", exp["root_cause_stage"]],
        ["Principal Dispatched", f"{exp['principal_record']['dispatched_qty']} {exp['principal_record']['unit']}"],
        ["Worker Confirmed Receipt", str(exp["worker_record"]["worker_received_qty"] or "Pending")],
        ["Reconciled Totals", json.dumps(exp["reconciliation_totals"])],
        ["Explanation Summary", exp["explanation_summary"]],
        ["Possible Causes", " | ".join(exp["possible_causes"]) or "None"],
        ["Missing Evidence", " | ".join(exp["missing_evidence"]) or "None"],
        ["Governance Note", exp["governance_note"]],
    ]
    pdf_bytes = render_pdf(
        f"Explainable Dispute Report — {exp['challan_number']}",
        headers,
        rows,
        {
            "workshop_name": "KaryaTrace Dispute Review",
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "row_count": len(rows),
            "gst_note": exp["governance_note"],
        },
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="dispute-{dispute_id}-report.pdf"'},
    )


# --- 6. Working Capital Risk Intelligence ---

@router.get("/working-capital")
def get_working_capital_risk(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return compute_working_capital_risk(db, current_user.workshop_id)
