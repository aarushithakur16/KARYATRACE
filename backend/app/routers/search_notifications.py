"""Global Search and Operational Notifications endpoints."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import (
    AuditLog,
    Challan,
    Dispute,
    JobWorker,
    Material,
    MaterialBatch,
    User,
)
from app.reconciliation import compute_challan_reconciliation

router = APIRouter(tags=["Search & Notifications"])


@router.get("/api/search")
def global_search(
    q: str = Query(..., min_length=1, max_length=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    wid = current_user.workshop_id
    term = f"%{q.strip()}%"

    challans = (
        db.query(Challan)
        .join(JobWorker)
        .filter(
            Challan.workshop_id == wid,
            or_(
                Challan.challan_number.ilike(term),
                Challan.process_type.ilike(term),
                JobWorker.name.ilike(term),
            ),
        )
        .limit(8)
        .all()
    )

    workers = (
        db.query(JobWorker)
        .filter(
            JobWorker.workshop_id == wid,
            or_(
                JobWorker.name.ilike(term),
                JobWorker.contact_person.ilike(term),
                JobWorker.city.ilike(term),
            ),
        )
        .limit(6)
        .all()
    )

    materials = (
        db.query(Material)
        .filter(
            Material.workshop_id == wid,
            or_(Material.name.ilike(term), Material.code.ilike(term)),
        )
        .limit(6)
        .all()
    )

    batches = (
        db.query(MaterialBatch)
        .filter(
            MaterialBatch.workshop_id == wid,
            or_(MaterialBatch.batch_number.ilike(term), MaterialBatch.heat_number.ilike(term)),
        )
        .limit(6)
        .all()
    )

    dispute_q = db.query(Dispute).filter(Dispute.workshop_id == wid)
    stripped = q.strip().upper().replace("DSP-", "")
    if stripped.isdigit():
        disputes = dispute_q.filter(Dispute.id == int(stripped)).limit(6).all()
    else:
        disputes = dispute_q.filter(Dispute.summary.ilike(term)).limit(6).all()

    return {
        "query": q,
        "challans": [
            {
                "id": c.id,
                "challan_number": c.challan_number,
                "worker_name": c.worker.name if c.worker else "",
                "status": c.status,
                "url": f"/app/challans/{c.id}",
            }
            for c in challans
        ],
        "workers": [
            {"id": w.id, "name": w.name, "city": w.city, "url": "/app/workers"}
            for w in workers
        ],
        "materials": [
            {"id": m.id, "code": m.code, "name": m.name, "url": "/app/materials"}
            for m in materials
        ],
        "batches": [
            {
                "id": b.id,
                "batch_number": b.batch_number,
                "material_name": b.material.name if b.material else "",
                "url": "/app/materials",
            }
            for b in batches
        ],
        "disputes": [
            {
                "id": d.id,
                "code": f"DSP-{d.id:04d}",
                "summary": d.summary,
                "status": d.status,
                "url": "/app/disputes",
            }
            for d in disputes
        ],
    }


@router.get("/api/notifications")
def get_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    wid = current_user.workshop_id
    today = date.today()
    items: List[Dict[str, Any]] = []

    # 1. Delayed challans & pending material
    challans = (
        db.query(Challan)
        .filter(Challan.workshop_id == wid, Challan.status.notin_(["cancelled", "reconciled", "draft"]))
        .all()
    )
    for c in challans:
        rec = compute_challan_reconciliation(db, c)
        if c.expected_return_date < today and rec["totals"]["pending"] > 0.001:
            days_late = (today - c.expected_return_date).days
            items.append(
                {
                    "id": f"delay-{c.id}",
                    "type": "delayed_challan",
                    "severity": "warning",
                    "title": f"Delayed Challan: {c.challan_number}",
                    "message": f"{rec['totals']['pending']} {rec['unit']} pending ({days_late}d overdue) at {c.worker.name if c.worker else 'worker'}.",
                    "url": f"/app/challans/{c.id}",
                    "timestamp": c.expected_return_date.isoformat(),
                }
            )

    # 2. Recent audit events for confirmations, disputes, mismatches
    recent_events = (
        db.query(AuditLog)
        .filter(
            AuditLog.workshop_id == wid,
            AuditLog.event_type.in_(
                [
                    "worker_receipt_confirmed",
                    "dispute_flagged",
                    "dispute_status_updated",
                    "worker_return_submitted",
                ]
            ),
        )
        .order_by(AuditLog.sequence_number.desc())
        .limit(10)
        .all()
    )
    for ev in recent_events:
        items.append(
            {
                "id": f"audit-{ev.id}",
                "type": ev.event_type,
                "severity": "warning" if ev.event_type == "dispute_flagged" else "info",
                "title": ev.event_type.replace("_", " ").title(),
                "message": f"{ev.actor_name} • {ev.entity_type.replace('_', ' ')}",
                "url": "/app/disputes" if "dispute" in ev.event_type else "/app/challans",
                "timestamp": ev.created_at.isoformat(),
            }
        )

    return {"count": len(items), "notifications": items[:15]}
