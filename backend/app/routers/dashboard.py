"""Dashboard analytics endpoint derived strictly from live database records."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import AuditLog, Challan, Dispute, JobWorker, User
from app.reconciliation import compute_challan_reconciliation

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    wid = current_user.workshop_id
    today = date.today()

    challans = (
        db.query(Challan)
        .filter(Challan.workshop_id == wid, Challan.status != "cancelled")
        .order_by(Challan.dispatch_date.desc(), Challan.id.desc())
        .all()
    )

    total_dispatched = 0.0
    total_returned_good = 0.0
    total_rework = 0.0
    total_scrap = 0.0
    total_process_loss = 0.0
    total_pending = 0.0
    total_variance = 0.0
    delayed_jobs = 0

    status_counts = defaultdict(int)
    daily_movement = defaultdict(lambda: {"date": "", "dispatched": 0.0, "returned": 0.0})
    worker_rollup = defaultdict(lambda: {"worker": "", "dispatched": 0.0, "returned": 0.0, "pending": 0.0})

    pending_overview = []

    for c in challans:
        rec = compute_challan_reconciliation(db, c)
        t = rec["totals"]
        total_dispatched += t["dispatched"]
        total_returned_good += t["good"]
        total_rework += t["rework"]
        total_scrap += t["scrap"]
        total_process_loss += t["process_loss"]
        total_pending += t["pending"]
        total_variance += t["variance"]
        status_counts[c.status] += 1

        if t["pending"] > 0.001 and c.expected_return_date < today and c.status not in ("reconciled", "cancelled"):
            delayed_jobs += 1

        dkey = c.dispatch_date.isoformat()
        daily_movement[dkey]["date"] = dkey
        daily_movement[dkey]["dispatched"] = round(daily_movement[dkey]["dispatched"] + t["dispatched"], 2)

        for r in c.returns:
            rkey = r.return_date.isoformat()
            daily_movement[rkey]["date"] = rkey
            ret_total = r.good_qty + r.rework_qty + r.scrap_qty + r.process_loss_qty
            daily_movement[rkey]["returned"] = round(daily_movement[rkey]["returned"] + ret_total, 2)

        wname = c.worker.name if c.worker else "Unknown"
        worker_rollup[wname]["worker"] = wname[:20]
        worker_rollup[wname]["dispatched"] = round(worker_rollup[wname]["dispatched"] + t["dispatched"], 2)
        worker_rollup[wname]["returned"] = round(
            worker_rollup[wname]["returned"] + t["good"] + t["rework"] + t["scrap"] + t["process_loss"], 2
        )
        worker_rollup[wname]["pending"] = round(worker_rollup[wname]["pending"] + t["pending"], 2)

        if t["pending"] > 0.001:
            pending_overview.append(
                {
                    "challan_id": c.id,
                    "challan_number": c.challan_number,
                    "worker_name": wname,
                    "process_type": c.process_type,
                    "dispatched": t["dispatched"],
                    "pending": t["pending"],
                    "unit": rec["unit"],
                    "expected_return_date": c.expected_return_date.isoformat(),
                    "overdue_days": max(0, (today - c.expected_return_date).days),
                    "status": c.status,
                }
            )

    active_workers = (
        db.query(JobWorker)
        .filter(JobWorker.workshop_id == wid, JobWorker.is_active.is_(True))
        .count()
    )

    open_disputes_q = (
        db.query(Dispute)
        .filter(Dispute.workshop_id == wid, Dispute.status.in_(["open", "under_review"]))
        .order_by(Dispute.created_at.desc())
        .all()
    )

    dispute_alerts = [
        {
            "id": d.id,
            "challan_id": d.challan_id,
            "challan_number": d.challan.challan_number if d.challan else "-",
            "dispute_type": d.dispute_type,
            "severity": d.severity,
            "status": d.status,
            "summary": d.summary,
            "variance_value": d.variance_value,
            "variance_pct": d.variance_pct,
            "unit": d.unit,
            "created_at": d.created_at.isoformat(),
        }
        for d in open_disputes_q[:6]
    ]

    recent_audit = (
        db.query(AuditLog)
        .filter(AuditLog.workshop_id == wid)
        .order_by(AuditLog.sequence_number.desc())
        .limit(8)
        .all()
    )
    recent_activity = [
        {
            "id": a.id,
            "sequence_number": a.sequence_number,
            "event_type": a.event_type,
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "actor_name": a.actor_name,
            "actor_type": a.actor_type,
            "created_at": a.created_at.isoformat(),
        }
        for a in recent_audit
    ]

    # Build chronological 14-day movement & loss/scrap chart
    loss_by_day = defaultdict(lambda: {"scrap": 0.0, "process_loss": 0.0})
    for c in challans:
        for r in c.returns:
            rkey = r.return_date.isoformat()
            loss_by_day[rkey]["scrap"] = round(loss_by_day[rkey]["scrap"] + r.scrap_qty, 2)
            loss_by_day[rkey]["process_loss"] = round(loss_by_day[rkey]["process_loss"] + r.process_loss_qty, 2)

    movement_series = []
    loss_scrap_trend = []
    for i in range(14, -1, -1):
        day = (today - timedelta(days=i)).isoformat()
        point = daily_movement.get(day, {"date": day, "dispatched": 0.0, "returned": 0.0})
        movement_series.append(
            {
                "date": day[5:],  # MM-DD
                "full_date": day,
                "dispatched": point["dispatched"],
                "returned": point["returned"],
            }
        )
        lp = loss_by_day.get(day, {"scrap": 0.0, "process_loss": 0.0})
        loss_scrap_trend.append(
            {
                "date": day[5:],
                "scrap": lp["scrap"],
                "process_loss": lp["process_loss"],
            }
        )

    # Priority alerts: overdue, unconfirmed, excessive loss, unresolved disputes, mismatches
    priority_alerts = []
    for c in challans:
        if c.status == "dispatched" and not c.worker_confirmed_at:
            priority_alerts.append(
                {
                    "category": "unconfirmed_challan",
                    "severity": "review",
                    "challan_id": c.id,
                    "challan_number": c.challan_number,
                    "message": f"{c.challan_number} ({c.worker.name if c.worker else 'Worker'}) awaiting QR gate confirmation.",
                }
            )
        if c.expected_return_date < today and c.status not in ("reconciled", "cancelled"):
            days_late = (today - c.expected_return_date).days
            priority_alerts.append(
                {
                    "category": "overdue_return",
                    "severity": "dispute" if days_late >= 3 else "review",
                    "challan_id": c.id,
                    "challan_number": c.challan_number,
                    "message": f"{c.challan_number} is {days_late} day(s) past expected return date.",
                }
            )
    for d in open_disputes_q[:5]:
        priority_alerts.append(
            {
                "category": d.dispute_type,
                "severity": d.severity,
                "challan_id": d.challan_id,
                "challan_number": d.challan.challan_number if d.challan else "-",
                "message": d.summary,
            }
        )

    total_outside = round(total_pending, 2)
    total_returned_all = round(total_returned_good + total_rework + total_scrap + total_process_loss, 2)
    reconciled_count = status_counts.get("reconciled", 0)
    completion_rate = round((reconciled_count / len(challans)) * 100.0, 1) if challans else 0.0

    return {
        "kpis": {
            "total_dispatched": round(total_dispatched, 2),
            "material_outside": total_outside,
            "material_returned": total_returned_all,
            "good_returned": round(total_returned_good, 2),
            "rework_qty": round(total_rework, 2),
            "scrap_qty": round(total_scrap, 2),
            "process_loss_qty": round(total_process_loss, 2),
            "pending_material": round(total_pending, 2),
            "variance_qty": round(total_variance, 2),
            "active_job_workers": active_workers,
            "open_disputes": len(open_disputes_q),
            "delayed_jobs": delayed_jobs,
            "total_challans": len(challans),
            "reconciled_challans": reconciled_count,
            "completion_rate_pct": completion_rate,
        },
        "movement_series": movement_series,
        "loss_scrap_trend": loss_scrap_trend,
        "worker_comparison": sorted(worker_rollup.values(), key=lambda x: x["dispatched"], reverse=True)[:6],
        "status_breakdown": [
            {"name": k.replace("_", " ").title(), "value": v, "key": k}
            for k, v in status_counts.items()
        ],
        "priority_alerts": priority_alerts[:10],
        "dispute_alerts": dispute_alerts,
        "pending_overview": sorted(pending_overview, key=lambda x: x["overdue_days"], reverse=True)[:6],
        "recent_activity": recent_activity,
    }
