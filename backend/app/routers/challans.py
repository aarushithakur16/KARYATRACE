"""Delivery challan management, QR code generation, and token revocation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.audit import append_audit_log
from app.auth import get_current_user
from app.config import settings
from app.database import get_db
from app.models import (
    Challan,
    ChallanItem,
    ConversionRule,
    JobWorker,
    LedgerEvent,
    Material,
    MaterialBatch,
    User,
    Workshop,
)
from app.qr_utils import generate_qr_data_url, generate_qr_png_bytes, generate_qr_token
from app.reconciliation import compute_challan_reconciliation, evaluate_challan_rules
from app.schemas import ChallanCreate, ChallanItemOut, ChallanUpdate, DisputeOut, EvidenceFileOut, LedgerEventOut, ReturnOut

router = APIRouter(prefix="/api/challans", tags=["Challans"])


def _next_challan_number(db: Session, workshop_id: int) -> str:
    year = datetime.now().year
    prefix = f"KT-{year}-"
    existing = (
        db.query(Challan.challan_number)
        .filter(Challan.workshop_id == workshop_id, Challan.challan_number.like(f"{prefix}%"))
        .all()
    )
    max_seq = 0
    for (num,) in existing:
        try:
            seq = int(num.split("-")[-1])
            if seq > max_seq:
                max_seq = seq
        except (ValueError, IndexError):
            continue
    return f"{prefix}{max_seq + 1:04d}"


def _qr_url(token: str) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}/qr/{token}"


def _serialize_challan_summary(db: Session, c: Challan) -> dict:
    rec = compute_challan_reconciliation(db, c)
    return {
        "id": c.id,
        "challan_number": c.challan_number,
        "worker_id": c.worker_id,
        "worker_name": c.worker.name if c.worker else None,
        "worker_city": c.worker.city if c.worker else None,
        "process_type": c.process_type,
        "status": c.status,
        "dispatch_date": c.dispatch_date.isoformat(),
        "expected_return_date": c.expected_return_date.isoformat(),
        "actual_return_date": c.actual_return_date.isoformat() if c.actual_return_date else None,
        "qr_token": c.qr_token,
        "qr_token_active": c.qr_token_active,
        "qr_url": _qr_url(c.qr_token),
        "vehicle_number": c.vehicle_number,
        "worker_confirmed_at": c.worker_confirmed_at.isoformat() if c.worker_confirmed_at else None,
        "item_count": len(c.items),
        "primary_material": c.items[0].material_name_snapshot if c.items else "-",
        "unit": rec["unit"],
        "totals": rec["totals"],
        "open_disputes": sum(1 for d in c.disputes if d.status in ("open", "under_review")),
        "evidence_count": len(c.evidence_files),
        "created_at": c.created_at.isoformat(),
    }


@router.get("")
def list_challans(
    search: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    worker_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Challan)
        .join(JobWorker)
        .filter(Challan.workshop_id == current_user.workshop_id)
    )
    if status_filter and status_filter != "all":
        q = q.filter(Challan.status == status_filter)
    if worker_id:
        q = q.filter(Challan.worker_id == worker_id)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Challan.challan_number.ilike(term),
                Challan.process_type.ilike(term),
                JobWorker.name.ilike(term),
            )
        )
    challans = q.order_by(Challan.created_at.desc(), Challan.id.desc()).all()
    return [_serialize_challan_summary(db, c) for c in challans]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_challan(
    payload: ChallanCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Prevent duplicate submissions using idempotency key
    if payload.idempotency_key:
        existing = (
            db.query(Challan)
            .filter(Challan.idempotency_key == payload.idempotency_key, Challan.workshop_id == current_user.workshop_id)
            .first()
        )
        if existing:
            return get_challan_detail(existing.id, current_user, db)

    worker = (
        db.query(JobWorker)
        .filter(JobWorker.id == payload.worker_id, JobWorker.workshop_id == current_user.workshop_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Selected job worker not found.")

    challan_number = _next_challan_number(db, current_user.workshop_id)
    challan = Challan(
        workshop_id=current_user.workshop_id,
        challan_number=challan_number,
        worker_id=worker.id,
        created_by_id=current_user.id,
        process_type=payload.process_type.strip(),
        status="dispatched",
        dispatch_date=payload.dispatch_date,
        expected_return_date=payload.expected_return_date,
        qr_token=generate_qr_token(),
        qr_token_active=True,
        qr_expires_at=datetime.now(timezone.utc) + timedelta(days=60),
        vehicle_number=payload.vehicle_number,
        remarks=payload.remarks,
        idempotency_key=payload.idempotency_key,
    )
    db.add(challan)
    db.flush()

    for line in payload.items:
        material = (
            db.query(Material)
            .filter(Material.id == line.material_id, Material.workshop_id == current_user.workshop_id)
            .first()
        )
        if not material:
            raise HTTPException(status_code=404, detail=f"Material ID {line.material_id} not found.")

        batch_snapshot = line.batch_number
        batch_id = line.batch_id
        if batch_id:
            batch = (
                db.query(MaterialBatch)
                .filter(MaterialBatch.id == batch_id, MaterialBatch.workshop_id == current_user.workshop_id)
                .first()
            )
            if not batch:
                raise HTTPException(status_code=404, detail=f"Batch ID {batch_id} not found.")
            batch_snapshot = batch.batch_number
            if batch.quantity_available >= line.dispatched_qty:
                batch.quantity_available = round(batch.quantity_available - line.dispatched_qty, 4)

        factor = line.input_per_output_unit
        output_unit = line.output_unit
        expected_loss = line.expected_loss_pct if line.expected_loss_pct is not None else material.standard_loss_pct

        if line.conversion_rule_id:
            rule = (
                db.query(ConversionRule)
                .filter(
                    ConversionRule.id == line.conversion_rule_id,
                    ConversionRule.workshop_id == current_user.workshop_id,
                )
                .first()
            )
            if not rule:
                raise HTTPException(status_code=404, detail="Conversion rule not found.")
            factor = rule.input_per_output_unit
            output_unit = rule.output_unit
            if line.expected_loss_pct is None:
                expected_loss = rule.expected_loss_pct

        expected_output_qty = round(line.dispatched_qty / factor, 2) if factor and factor > 0 else None
        unit = line.unit or material.primary_unit

        item = ChallanItem(
            challan_id=challan.id,
            material_id=material.id,
            batch_id=batch_id,
            conversion_rule_id=line.conversion_rule_id,
            material_name_snapshot=material.name,
            batch_number_snapshot=batch_snapshot,
            dispatched_qty=line.dispatched_qty,
            unit=unit,
            output_unit=output_unit,
            expected_output_qty=expected_output_qty,
            input_per_output_unit=factor,
            expected_loss_pct=expected_loss,
        )
        db.add(item)
        db.flush()

        db.add(
            LedgerEvent(
                workshop_id=current_user.workshop_id,
                challan_id=challan.id,
                challan_item_id=item.id,
                event_type="dispatch",
                category="dispatched",
                delta_qty=line.dispatched_qty,
                input_unit=unit,
                actor_type="user",
                actor_id=current_user.id,
                actor_name=current_user.full_name,
                reason=f"Initial dispatch to {worker.name} ({challan.process_type})",
            )
        )

    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="challan_created",
        entity_type="challan",
        entity_id=challan.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={
            "challan_number": challan.challan_number,
            "worker_name": worker.name,
            "process_type": challan.process_type,
            "item_count": len(payload.items),
            "dispatch_date": challan.dispatch_date.isoformat(),
        },
    )

    workshop = db.query(Workshop).filter(Workshop.id == current_user.workshop_id).first()
    evaluate_challan_rules(db, challan, workshop, actor_name="KaryaTrace Rule Engine")
    db.commit()
    db.refresh(challan)
    return get_challan_detail(challan.id, current_user, db)


@router.patch("/{challan_id}")
def update_challan(
    challan_id: int,
    payload: ChallanUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = (
        db.query(Challan)
        .filter(Challan.id == challan_id, Challan.workshop_id == current_user.workshop_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Challan not found.")

    if c.status == "reconciled":
        raise HTTPException(status_code=400, detail="Reconciled challans cannot be edited.")

    updates = payload.model_dump(exclude_unset=True)
    if "expected_return_date" in updates and updates["expected_return_date"] < c.dispatch_date:
        raise HTTPException(status_code=400, detail="Expected return date cannot be before dispatch date.")

    if updates.get("status") == "cancelled" and len(c.returns) > 0:
        raise HTTPException(status_code=400, detail="Cannot cancel a challan that already has recorded returns.")

    for k, v in updates.items():
        setattr(c, k, v)

    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="challan_updated",
        entity_type="challan",
        entity_id=c.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={"challan_number": c.challan_number, "updates": {k: str(v) for k, v in updates.items()}},
    )
    db.commit()
    return get_challan_detail(c.id, current_user, db)


@router.get("/{challan_id}")
def get_challan_detail(
    challan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = (
        db.query(Challan)
        .filter(Challan.id == challan_id, Challan.workshop_id == current_user.workshop_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Challan not found.")

    workshop = db.query(Workshop).filter(Workshop.id == current_user.workshop_id).first()
    rec = compute_challan_reconciliation(db, c)
    qr_url = _qr_url(c.qr_token)

    return {
        "id": c.id,
        "challan_number": c.challan_number,
        "process_type": c.process_type,
        "status": c.status,
        "dispatch_date": c.dispatch_date.isoformat(),
        "expected_return_date": c.expected_return_date.isoformat(),
        "actual_return_date": c.actual_return_date.isoformat() if c.actual_return_date else None,
        "vehicle_number": c.vehicle_number,
        "remarks": c.remarks,
        "qr_token": c.qr_token,
        "qr_token_active": c.qr_token_active,
        "qr_url": qr_url,
        "qr_image_data_url": generate_qr_data_url(qr_url),
        "worker_confirmed_at": c.worker_confirmed_at.isoformat() if c.worker_confirmed_at else None,
        "worker_confirmed_by": c.worker_confirmed_by,
        "worker_confirmation_note": c.worker_confirmation_note,
        "workshop": {
            "name": workshop.name,
            "gstin": workshop.gstin,
            "address": workshop.address,
            "city": workshop.city,
            "state": workshop.state,
            "phone": workshop.phone,
        },
        "worker": {
            "id": c.worker.id,
            "name": c.worker.name,
            "contact_person": c.worker.contact_person,
            "phone": c.worker.phone,
            "address": c.worker.address,
            "city": c.worker.city,
            "gstin": c.worker.gstin,
        }
        if c.worker
        else None,
        "items": [ChallanItemOut.model_validate(i).model_dump() for i in c.items],
        "reconciliation": rec,
        "returns": [ReturnOut.model_validate(r).model_dump() for r in sorted(c.returns, key=lambda x: x.created_at, reverse=True)],
        "ledger_events": [
            LedgerEventOut.model_validate(e).model_dump()
            for e in sorted(c.ledger_events, key=lambda x: (x.created_at, x.id), reverse=True)
        ],
        "evidence_files": [
            {**EvidenceFileOut.model_validate(f).model_dump(), "challan_number": c.challan_number}
            for f in sorted(c.evidence_files, key=lambda x: x.created_at, reverse=True)
        ],
        "disputes": [
            {
                **DisputeOut.model_validate(d).model_dump(),
                "challan_number": c.challan_number,
                "worker_name": c.worker.name if c.worker else None,
            }
            for d in sorted(c.disputes, key=lambda x: x.created_at, reverse=True)
        ],
        "created_at": c.created_at.isoformat(),
    }


@router.get("/{challan_id}/qr.png")
def download_qr_png(
    challan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = (
        db.query(Challan)
        .filter(Challan.id == challan_id, Challan.workshop_id == current_user.workshop_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Challan not found.")
    png_bytes = generate_qr_png_bytes(_qr_url(c.qr_token))
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{c.challan_number}-qr.png"'},
    )


@router.post("/{challan_id}/qr/regenerate")
def regenerate_qr_token(
    challan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = (
        db.query(Challan)
        .filter(Challan.id == challan_id, Challan.workshop_id == current_user.workshop_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Challan not found.")

    c.qr_token = generate_qr_token()
    c.qr_token_active = True
    c.qr_token_created_at = datetime.now(timezone.utc)
    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="qr_token_regenerated",
        entity_type="challan",
        entity_id=c.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={"challan_number": c.challan_number},
    )
    db.commit()
    qr_url = _qr_url(c.qr_token)
    return {
        "qr_token": c.qr_token,
        "qr_token_active": c.qr_token_active,
        "qr_url": qr_url,
        "qr_image_data_url": generate_qr_data_url(qr_url),
    }


@router.post("/{challan_id}/qr/revoke")
def revoke_qr_token(
    challan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = (
        db.query(Challan)
        .filter(Challan.id == challan_id, Challan.workshop_id == current_user.workshop_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Challan not found.")

    c.qr_token_active = False
    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="qr_token_revoked",
        entity_type="challan",
        entity_id=c.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={"challan_number": c.challan_number},
    )
    db.commit()
    return {"message": "QR access link has been revoked.", "qr_token_active": False}
