"""Dispute management and tolerance-rule evaluation endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.audit import append_audit_log
from app.auth import get_current_user
from app.database import get_db
from app.models import Challan, Dispute, User, Workshop
from app.reconciliation import evaluate_challan_rules
from app.schemas import DisputeOut, DisputeResolveRequest

router = APIRouter(prefix="/api/disputes", tags=["Disputes"])


def _serialize(db: Session, d: Dispute) -> DisputeOut:
    out = DisputeOut.model_validate(d)
    out.challan_number = d.challan.challan_number if d.challan else None
    out.worker_name = d.challan.worker.name if (d.challan and d.challan.worker) else None
    if d.resolved_by_id:
        u = db.query(User).filter(User.id == d.resolved_by_id).first()
        out.resolved_by_name = u.full_name if u else None
    return out


@router.get("", response_model=List[DisputeOut])
def list_disputes(
    status_filter: Optional[str] = Query(None, alias="status"),
    severity: Optional[str] = Query(None),
    dispute_type: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Dispute).filter(Dispute.workshop_id == current_user.workshop_id)
    if status_filter and status_filter != "all":
        q = q.filter(Dispute.status == status_filter)
    if severity and severity != "all":
        q = q.filter(Dispute.severity == severity)
    if dispute_type and dispute_type != "all":
        q = q.filter(Dispute.dispute_type == dispute_type)
    disputes = q.order_by(Dispute.created_at.desc(), Dispute.id.desc()).all()
    return [_serialize(db, d) for d in disputes]


@router.post("/rescan")
def rescan_all_challans(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Run deterministic rule engine across active challans (never settles disputes automatically)."""
    workshop = db.query(Workshop).filter(Workshop.id == current_user.workshop_id).first()
    challans = (
        db.query(Challan)
        .filter(
            Challan.workshop_id == current_user.workshop_id,
            Challan.status.notin_(["cancelled", "draft", "reconciled"]),
        )
        .all()
    )
    flagged = 0
    for c in challans:
        flagged += len(evaluate_challan_rules(db, c, workshop))
    db.commit()
    return {"message": f"Scanned {len(challans)} active challans. Flagged {flagged} new exceptions.", "flagged": flagged}


@router.patch("/{dispute_id}", response_model=DisputeOut)
def update_dispute_status(
    dispute_id: int,
    payload: DisputeResolveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dispute = (
        db.query(Dispute)
        .filter(Dispute.id == dispute_id, Dispute.workshop_id == current_user.workshop_id)
        .first()
    )
    if not dispute:
        raise HTTPException(status_code=404, detail="Dispute not found.")

    if payload.status in ("resolved", "rejected", "dismissed") and current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only Principal Administrators can finalize, resolve, or reject disputes.",
        )

    previous_status = dispute.status
    dispute.status = payload.status
    dispute.resolution_note = payload.resolution_note.strip()
    if payload.status in ("resolved", "rejected", "dismissed"):
        dispute.resolved_by_id = current_user.id
        dispute.resolved_at = datetime.now(timezone.utc)

    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="dispute_status_updated",
        entity_type="dispute",
        entity_id=dispute.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={
            "previous_status": previous_status,
            "new_status": payload.status,
            "resolution_note": dispute.resolution_note,
        },
    )

    # Re-evaluate challan status after human decision
    if dispute.challan:
        workshop = db.query(Workshop).filter(Workshop.id == current_user.workshop_id).first()
        evaluate_challan_rules(db, dispute.challan, workshop)

    db.commit()
    db.refresh(dispute)
    return _serialize(db, dispute)
