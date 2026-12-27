"""Public no-login QR-based Job Worker Portal endpoints."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.audit import append_audit_log
from app.database import get_db
from app.models import (
    Challan,
    ChallanItem,
    EvidenceFile,
    LedgerEvent,
    MaterialReturn,
    Workshop,
)
from app.reconciliation import compute_challan_reconciliation, evaluate_challan_rules
from app.schemas import ReturnCreateRequest, WorkerConfirmRequest
from app.storage import validate_and_save_upload

router = APIRouter(prefix="/api/public/qr", tags=["Worker QR Portal (Public)"])


def _get_active_challan_by_token(db: Session, token: str) -> Challan:
    if not token or len(token) < 16:
        raise HTTPException(status_code=404, detail="Invalid QR access link.")
    challan = db.query(Challan).filter(Challan.qr_token == token).first()
    if not challan:
        raise HTTPException(status_code=404, detail="Challan QR link not found.")
    if not challan.qr_token_active:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This QR access link has been revoked by the workshop. Please request an updated challan.",
        )
    if challan.qr_expires_at is not None:
        exp = challan.qr_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > exp:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="This QR access link has expired. Please request a refreshed QR code from the workshop.",
            )
    if challan.status == "cancelled":
        raise HTTPException(status_code=400, detail="This challan has been cancelled.")
    return challan


@router.get("/{token}")
def get_public_challan(token: str, db: Session = Depends(get_db)):
    challan = _get_active_challan_by_token(db, token)
    workshop = db.query(Workshop).filter(Workshop.id == challan.workshop_id).first()
    rec = compute_challan_reconciliation(db, challan)

    return {
        "challan_number": challan.challan_number,
        "process_type": challan.process_type,
        "status": challan.status,
        "dispatch_date": challan.dispatch_date.isoformat(),
        "expected_return_date": challan.expected_return_date.isoformat(),
        "vehicle_number": challan.vehicle_number,
        "remarks": challan.remarks,
        "worker_confirmed_at": challan.worker_confirmed_at.isoformat() if challan.worker_confirmed_at else None,
        "worker_confirmed_by": challan.worker_confirmed_by,
        "worker_confirmation_note": challan.worker_confirmation_note,
        "workshop_name": workshop.name if workshop else "",
        "workshop_city": workshop.city if workshop else "",
        "workshop_phone": workshop.phone if workshop else "",
        "worker_name": challan.worker.name if challan.worker else "",
        "reconciliation": rec,
        "items": [
            {
                "id": item.id,
                "material_name": item.material_name_snapshot,
                "batch_number": item.batch_number_snapshot,
                "dispatched_qty": item.dispatched_qty,
                "unit": item.unit,
                "output_unit": item.output_unit,
                "expected_output_qty": item.expected_output_qty,
                "input_per_output_unit": item.input_per_output_unit,
                "expected_loss_pct": item.expected_loss_pct,
                "worker_received_qty": item.worker_received_qty,
                "mismatch_reported": item.mismatch_reported,
                "mismatch_reason": item.mismatch_reason,
            }
            for item in challan.items
        ],
        "recent_returns": [
            {
                "id": r.id,
                "return_date": r.return_date.isoformat(),
                "good_qty": r.good_qty,
                "good_output_qty": r.good_output_qty,
                "rework_qty": r.rework_qty,
                "scrap_qty": r.scrap_qty,
                "process_loss_qty": r.process_loss_qty,
                "unit": r.unit,
                "notes": r.notes,
                "submitted_via": r.submitted_via,
            }
            for r in sorted(challan.returns, key=lambda x: x.created_at, reverse=True)[:10]
        ],
        "evidence_count": len(challan.evidence_files),
    }


@router.post("/{token}/confirm")
def worker_confirm_receipt(token: str, payload: WorkerConfirmRequest, db: Session = Depends(get_db)):
    challan = _get_active_challan_by_token(db, token)
    workshop = db.query(Workshop).filter(Workshop.id == challan.workshop_id).first()

    items_by_id = {item.id: item for item in challan.items}
    mismatch_count = 0

    for inp in payload.items:
        item = items_by_id.get(inp.challan_item_id)
        if not item:
            raise HTTPException(status_code=404, detail=f"Challan item {inp.challan_item_id} not found.")
        item.worker_received_qty = round(inp.received_qty, 4)
        is_mismatch = abs(inp.received_qty - item.dispatched_qty) > 0.001
        item.mismatch_reported = is_mismatch or bool(inp.mismatch_reason)
        if inp.mismatch_reason:
            item.mismatch_reason = inp.mismatch_reason.strip()
        if item.mismatch_reported:
            mismatch_count += 1

    challan.worker_confirmed_at = datetime.now(timezone.utc)
    challan.worker_confirmed_by = payload.confirmed_by.strip()
    challan.worker_confirmation_note = (payload.note or "").strip() or None

    append_audit_log(
        db,
        workshop_id=challan.workshop_id,
        event_type="worker_receipt_confirmed",
        entity_type="challan",
        entity_id=challan.id,
        actor_type="worker",
        actor_name=payload.confirmed_by.strip(),
        payload={
            "challan_number": challan.challan_number,
            "mismatch_count": mismatch_count,
            "items": [
                {
                    "challan_item_id": i.challan_item_id,
                    "received_qty": i.received_qty,
                    "mismatch_reason": i.mismatch_reason,
                }
                for i in payload.items
            ],
            "note": payload.note,
        },
    )

    new_disputes = evaluate_challan_rules(db, challan, workshop, actor_name="KaryaTrace Rule Engine")
    db.commit()
    return {
        "message": "Receipt confirmation recorded."
        + (" Discrepancy flagged for workshop review." if new_disputes or mismatch_count else ""),
        "status": challan.status,
        "disputes_flagged": len(new_disputes),
        "reconciliation": compute_challan_reconciliation(db, challan),
    }


@router.post("/{token}/returns", status_code=status.HTTP_201_CREATED)
def worker_submit_return(token: str, payload: ReturnCreateRequest, db: Session = Depends(get_db)):
    challan = _get_active_challan_by_token(db, token)
    workshop = db.query(Workshop).filter(Workshop.id == challan.workshop_id).first()

    if payload.idempotency_key:
        dup = (
            db.query(MaterialReturn)
            .filter(MaterialReturn.idempotency_key == payload.idempotency_key)
            .first()
        )
        if dup:
            return {
                "message": "Return submission already recorded.",
                "return_id": dup.id,
                "reconciliation": compute_challan_reconciliation(db, challan),
            }

    item = (
        db.query(ChallanItem)
        .filter(ChallanItem.id == payload.challan_item_id, ChallanItem.challan_id == challan.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Challan item not found.")

    total_entry = payload.good_qty + payload.rework_qty + payload.scrap_qty + payload.process_loss_qty
    if total_entry <= 0:
        raise HTTPException(status_code=400, detail="Enter at least one quantity greater than zero.")

    actor_name = (payload.submitted_by_name or challan.worker_confirmed_by or challan.worker.name).strip()

    ret = MaterialReturn(
        challan_id=challan.id,
        challan_item_id=item.id,
        submitted_via="portal",
        worker_name_snapshot=actor_name,
        return_date=payload.return_date or date.today(),
        good_qty=round(payload.good_qty, 4),
        good_output_qty=round(payload.good_output_qty, 4) if payload.good_output_qty is not None else None,
        rework_qty=round(payload.rework_qty, 4),
        scrap_qty=round(payload.scrap_qty, 4),
        process_loss_qty=round(payload.process_loss_qty, 4),
        unit=item.unit,
        output_unit=item.output_unit,
        notes=(payload.notes or "").strip() or None,
        idempotency_key=payload.idempotency_key,
    )
    db.add(ret)
    db.flush()

    for cat, etype, qty_val in [
        ("good", "return_good", ret.good_qty),
        ("rework", "return_rework", ret.rework_qty),
        ("scrap", "return_scrap", ret.scrap_qty),
        ("process_loss", "process_loss", ret.process_loss_qty),
    ]:
        if qty_val > 0:
            db.add(
                LedgerEvent(
                    workshop_id=challan.workshop_id,
                    challan_id=challan.id,
                    challan_item_id=item.id,
                    event_type=etype,
                    category=cat,
                    delta_qty=qty_val,
                    input_unit=item.unit,
                    output_qty=ret.good_output_qty if cat == "good" else None,
                    output_unit=item.output_unit if cat == "good" else None,
                    actor_type="worker",
                    actor_name=actor_name,
                    reason=ret.notes or f"Worker portal partial return ({cat})",
                    reference_type="return",
                    reference_id=ret.id,
                )
            )

    append_audit_log(
        db,
        workshop_id=challan.workshop_id,
        event_type="worker_return_submitted",
        entity_type="return",
        entity_id=ret.id,
        actor_type="worker",
        actor_name=actor_name,
        payload={
            "challan_number": challan.challan_number,
            "good_qty": ret.good_qty,
            "good_output_qty": ret.good_output_qty,
            "rework_qty": ret.rework_qty,
            "scrap_qty": ret.scrap_qty,
            "process_loss_qty": ret.process_loss_qty,
            "unit": item.unit,
        },
    )

    new_disputes = evaluate_challan_rules(db, challan, workshop, actor_name="KaryaTrace Rule Engine")
    db.commit()
    return {
        "message": "Partial return recorded successfully."
        + (" An exception was flagged for workshop review." if new_disputes else ""),
        "return_id": ret.id,
        "status": challan.status,
        "disputes_flagged": len(new_disputes),
        "reconciliation": compute_challan_reconciliation(db, challan),
    }


@router.post("/{token}/evidence", status_code=status.HTTP_201_CREATED)
async def worker_upload_evidence(
    token: str,
    file: UploadFile = File(...),
    file_type: str = Form("return_image"),
    uploaded_by_name: str = Form("Job Worker"),
    caption: Optional[str] = Form(None),
    return_id: Optional[int] = Form(None),
    db: Session = Depends(get_db),
):
    challan = _get_active_challan_by_token(db, token)
    if file_type not in ("challan_image", "return_image", "confirmation_photo", "dispute_evidence", "other"):
        file_type = "return_image"

    orig_name, stored_name, content_type, size_bytes, sha256_hex = await validate_and_save_upload(file)
    ev = EvidenceFile(
        workshop_id=challan.workshop_id,
        challan_id=challan.id,
        return_id=return_id,
        file_type=file_type,
        original_filename=orig_name,
        stored_filename=stored_name,
        storage_backend="local",
        content_type=content_type,
        file_size_bytes=size_bytes,
        sha256_checksum=sha256_hex,
        uploaded_by_type="worker",
        uploaded_by_name=(uploaded_by_name or "Job Worker").strip()[:120],
        caption=(caption or "").strip() or None,
    )
    db.add(ev)
    db.flush()

    append_audit_log(
        db,
        workshop_id=challan.workshop_id,
        event_type="evidence_uploaded",
        entity_type="evidence",
        entity_id=ev.id,
        actor_type="worker",
        actor_name=ev.uploaded_by_name,
        payload={
            "challan_number": challan.challan_number,
            "filename": orig_name,
            "sha256": sha256_hex,
            "file_type": file_type,
        },
    )
    db.commit()
    return {
        "id": ev.id,
        "original_filename": ev.original_filename,
        "sha256_checksum": ev.sha256_checksum,
        "message": "Photo evidence uploaded and checksum logged.",
    }
