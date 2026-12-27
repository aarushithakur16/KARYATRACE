"""Working Capital Risk Intelligence Service.

Computes INR material value exposure using actual Material.unit_cost_inr records
and deterministic reconciliation balances. All figures are clearly labelled as
operational estimates rather than audited financial statements.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models import Challan, Material
from app.reconciliation import compute_item_reconciliation


def compute_working_capital_risk(db: Session, workshop_id: int) -> Dict[str, Any]:
    today = date.today()
    materials = {m.id: m for m in db.query(Material).filter(Material.workshop_id == workshop_id).all()}
    challans = (
        db.query(Challan)
        .filter(Challan.workshop_id == workshop_id, Challan.status != "cancelled")
        .order_by(Challan.dispatch_date.asc())
        .all()
    )

    total_dispatched_inr = 0.0
    total_returned_inr = 0.0
    total_outside_inr = 0.0
    total_pending_inr = 0.0
    total_disputed_inr = 0.0
    total_delayed_inr = 0.0

    worker_map: Dict[int, Dict[str, Any]] = {}
    delayed_jobs: List[Dict[str, Any]] = []
    trend_map: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"date": "", "dispatched_inr": 0.0, "outside_inr": 0.0}
    )

    materials_without_cost = 0
    for m in materials.values():
        if (m.unit_cost_inr or 0.0) <= 0.0:
            materials_without_cost += 1

    for c in challans:
        challan_dispatched_inr = 0.0
        challan_returned_inr = 0.0
        challan_pending_inr = 0.0
        challan_outside_inr = 0.0

        for item in c.items:
            mat = materials.get(item.material_id)
            unit_cost = float(mat.unit_cost_inr or 0.0) if mat else 0.0
            rec = compute_item_reconciliation(db, item)

            disp_val = rec["dispatched"] * unit_cost
            ret_val = (rec["good"] + rec["scrap"] + rec["process_loss"]) * unit_cost
            pend_val = rec["pending"] * unit_cost
            out_val = (rec["pending"] + rec["rework"]) * unit_cost

            challan_dispatched_inr += disp_val
            challan_returned_inr += ret_val
            challan_pending_inr += pend_val
            challan_outside_inr += out_val

        total_dispatched_inr += challan_dispatched_inr
        total_returned_inr += challan_returned_inr
        total_pending_inr += challan_pending_inr
        total_outside_inr += challan_outside_inr

        is_delayed = challan_pending_inr > 0.01 and c.expected_return_date < today and c.status != "reconciled"
        if c.status == "disputed":
            total_disputed_inr += challan_outside_inr
        if is_delayed:
            total_delayed_inr += challan_outside_inr
            delayed_jobs.append(
                {
                    "challan_id": c.id,
                    "challan_number": c.challan_number,
                    "worker_name": c.worker.name if c.worker else "Unknown",
                    "expected_return_date": c.expected_return_date.isoformat(),
                    "overdue_days": (today - c.expected_return_date).days,
                    "locked_value_inr": round(challan_outside_inr, 2),
                }
            )

        w_id = c.worker_id
        w_entry = worker_map.setdefault(
            w_id,
            {
                "worker_id": w_id,
                "worker_name": c.worker.name if c.worker else "Unknown",
                "city": c.worker.city if c.worker else "",
                "dispatched_inr": 0.0,
                "returned_inr": 0.0,
                "outside_inr": 0.0,
                "disputed_inr": 0.0,
                "active_challans": 0,
            },
        )
        w_entry["dispatched_inr"] = round(w_entry["dispatched_inr"] + challan_dispatched_inr, 2)
        w_entry["returned_inr"] = round(w_entry["returned_inr"] + challan_returned_inr, 2)
        w_entry["outside_inr"] = round(w_entry["outside_inr"] + challan_outside_inr, 2)
        if c.status == "disputed":
            w_entry["disputed_inr"] = round(w_entry["disputed_inr"] + challan_outside_inr, 2)
        if c.status not in ("reconciled", "cancelled"):
            w_entry["active_challans"] += 1

        dkey = c.dispatch_date.isoformat()
        trend_map[dkey]["date"] = dkey[5:]
        trend_map[dkey]["dispatched_inr"] = round(trend_map[dkey]["dispatched_inr"] + challan_dispatched_inr, 2)
        trend_map[dkey]["outside_inr"] = round(trend_map[dkey]["outside_inr"] + challan_outside_inr, 2)

    worker_summaries = sorted(worker_map.values(), key=lambda x: x["outside_inr"], reverse=True)
    delayed_jobs.sort(key=lambda x: x["locked_value_inr"], reverse=True)

    return {
        "kpis": {
            "total_dispatched_inr": round(total_dispatched_inr, 2),
            "material_outside_inr": round(total_outside_inr, 2),
            "material_returned_inr": round(total_returned_inr, 2),
            "pending_material_inr": round(total_pending_inr, 2),
            "disputed_material_inr": round(total_disputed_inr, 2),
            "delayed_job_inr": round(total_delayed_inr, 2),
            "estimated_exposure_inr": round(total_outside_inr, 2),
        },
        "worker_summaries": worker_summaries,
        "delayed_jobs": delayed_jobs,
        "exposure_trend": list(trend_map.values()),
        "valuation_note": (
            "Operational working-capital estimate calculated from Material unit cost (INR) × "
            "deterministic ledger quantities. Not an audited financial statement."
            + (
                f" Note: {materials_without_cost} material(s) have ₹0 unit cost configured."
                if materials_without_cost > 0
                else ""
            )
        ),
    }
