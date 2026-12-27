"""Job Worker management endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.audit import append_audit_log
from app.auth import get_current_user
from app.database import get_db
from app.models import Challan, Dispute, JobWorker, User
from app.reconciliation import compute_challan_reconciliation
from app.schemas import JobWorkerCreate, JobWorkerOut, JobWorkerUpdate

router = APIRouter(prefix="/api/workers", tags=["Job Workers"])


def _enrich_worker(db: Session, w: JobWorker) -> JobWorkerOut:
    challans = db.query(Challan).filter(Challan.worker_id == w.id).all()
    active_cnt = sum(1 for c in challans if c.status in ("dispatched", "received", "partially_returned", "disputed"))
    dispatched = 0.0
    pending = 0.0
    for c in challans:
        if c.status == "cancelled":
            continue
        t = compute_challan_reconciliation(db, c)["totals"]
        dispatched += t["dispatched"]
        pending += t["pending"]
    open_disputes = (
        db.query(Dispute)
        .join(Challan)
        .filter(Challan.worker_id == w.id, Dispute.status.in_(["open", "under_review"]))
        .count()
    )
    out = JobWorkerOut.model_validate(w)
    out.total_challans = len(challans)
    out.active_challans = active_cnt
    out.open_disputes = open_disputes
    out.total_dispatched_kg = round(dispatched, 2)
    out.total_pending_kg = round(pending, 2)
    return out


@router.get("", response_model=List[JobWorkerOut])
def list_workers(
    search: Optional[str] = Query(None),
    capability: Optional[str] = Query(None),
    active_only: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(JobWorker).filter(JobWorker.workshop_id == current_user.workshop_id)
    if active_only:
        q = q.filter(JobWorker.is_active.is_(True))
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                JobWorker.name.ilike(term),
                JobWorker.contact_person.ilike(term),
                JobWorker.city.ilike(term),
                JobWorker.phone.ilike(term),
                JobWorker.capabilities.ilike(term),
            )
        )
    if capability:
        q = q.filter(JobWorker.capabilities.ilike(f"%{capability.strip()}%"))

    workers = q.order_by(JobWorker.name.asc()).all()
    return [_enrich_worker(db, w) for w in workers]


@router.post("", response_model=JobWorkerOut, status_code=status.HTTP_201_CREATED)
def create_worker(
    payload: JobWorkerCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = JobWorker(workshop_id=current_user.workshop_id, **payload.model_dump())
    db.add(worker)
    db.flush()
    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="worker_created",
        entity_type="job_worker",
        entity_id=worker.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={"name": worker.name, "city": worker.city, "capabilities": worker.capabilities},
    )
    db.commit()
    db.refresh(worker)
    return _enrich_worker(db, worker)


@router.get("/{worker_id}")
def get_worker_detail(
    worker_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = (
        db.query(JobWorker)
        .filter(JobWorker.id == worker_id, JobWorker.workshop_id == current_user.workshop_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Job worker not found.")

    challans = (
        db.query(Challan)
        .filter(Challan.worker_id == worker.id)
        .order_by(Challan.dispatch_date.desc(), Challan.id.desc())
        .all()
    )
    history = []
    for c in challans:
        rec = compute_challan_reconciliation(db, c)
        history.append(
            {
                "id": c.id,
                "challan_number": c.challan_number,
                "process_type": c.process_type,
                "dispatch_date": c.dispatch_date.isoformat(),
                "expected_return_date": c.expected_return_date.isoformat(),
                "status": c.status,
                "totals": rec["totals"],
                "unit": rec["unit"],
            }
        )

    return {
        "worker": _enrich_worker(db, worker),
        "challans": history,
    }


@router.patch("/{worker_id}", response_model=JobWorkerOut)
def update_worker(
    worker_id: int,
    payload: JobWorkerUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    worker = (
        db.query(JobWorker)
        .filter(JobWorker.id == worker_id, JobWorker.workshop_id == current_user.workshop_id)
        .first()
    )
    if not worker:
        raise HTTPException(status_code=404, detail="Job worker not found.")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(worker, k, v)

    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="worker_updated",
        entity_type="job_worker",
        entity_id=worker.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={"name": worker.name, "updates": updates},
    )
    db.commit()
    db.refresh(worker)
    return _enrich_worker(db, worker)
