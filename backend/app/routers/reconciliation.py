"""Material reconciliation engine endpoints (returns, rework transfer, manual corrections)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.audit import append_audit_log
from app.auth import get_current_user
from app.database import get_db
from app.models import (
    Challan,
    ChallanItem,
    LedgerEvent,
    MaterialReturn,
    User,
    Workshop,
)
from app.reconciliation import (
    compute_challan_reconciliation,
    compute_item_reconciliation,
    evaluate_challan_rules,
)
from app.schemas import ManualCorrectionRequest, ReturnCreateRequest, ReworkTransferRequest

router = APIRouter(prefix="/api/reconciliation", tags=["Reconciliation Engine"])


@router.get("")
def list_reconciliation_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    challans = (
        db.query(Challan)
        .filter(Challan.workshop_id == current_user.workshop_id, Challan.status != "cancelled")
        .order_by(Challan.dispatch_date.desc(), Challan.id.desc())
        .all()
    )
    records = [compute_challan_reconciliation(db, c) for c in challans]
    agg = {
        "dispatched": round(sum(r["totals"]["dispatched"] for r in records), 2),
        "good": round(sum(r["totals"]["good"] for r in records), 2),
        "rework": round(sum(r["totals"]["rework"] for r in records), 2),
        "scrap": round(sum(r["totals"]["scrap"] for r in records), 2),
        "process_loss": round(sum(r["totals"]["process_loss"] for r in records), 2),
        "pending": round(sum(r["totals"]["pending"] for r in records), 2),
        "variance": round(sum(r["totals"]["variance"] for r in records), 2),
    }
    agg["formula_sum"] = round(
        agg["good"] + agg["rework"] + agg["scrap"] + agg["process_loss"] + agg["pending"] + agg["variance"], 2
    )
    agg["balanced"] = abs(agg["dispatched"] - agg["formula_sum"]) < 0.01

    return {
        "formula": "Dispatched = Good + Rework + Scrap + Process Loss + Pending + Variance",
        "aggregate": agg,
        "challans": records,
    }


@router.get("/{challan_id}")
def get_challan_reconciliation(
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
    return compute_challan_reconciliation(db, c)


@router.post("/{challan_id}/returns", status_code=status.HTTP_201_CREATED)
def record_dashboard_return(
    challan_id: int,
    payload: ReturnCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    challan = (
        db.query(Challan)
        .filter(Challan.id == challan_id, Challan.workshop_id == current_user.workshop_id)
        .first()
    )
    if not challan:
        raise HTTPException(status_code=404, detail="Challan not found.")
    item = (
        db.query(ChallanItem)
        .filter(ChallanItem.id == payload.challan_item_id, ChallanItem.challan_id == challan.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Challan item not found.")
    if payload.good_qty + payload.rework_qty + payload.scrap_qty + payload.process_loss_qty <= 0:
        raise HTTPException(status_code=400, detail="Enter at least one quantity greater than zero.")

    ret = MaterialReturn(
        challan_id=challan.id,
        challan_item_id=item.id,
        recorded_by_user_id=current_user.id,
        submitted_via="dashboard",
        worker_name_snapshot=payload.submitted_by_name or current_user.full_name,
        return_date=payload.return_date or date.today(),
        good_qty=round(payload.good_qty, 4),
        good_output_qty=round(payload.good_output_qty, 4) if payload.good_output_qty is not None else None,
        rework_qty=round(payload.rework_qty, 4),
        scrap_qty=round(payload.scrap_qty, 4),
        process_loss_qty=round(payload.process_loss_qty, 4),
        unit=item.unit,
        output_unit=item.output_unit,
        notes=payload.notes,
        idempotency_key=payload.idempotency_key,
    )
    db.add(ret)
    db.flush()

    for cat, etype, val in [
        ("good", "return_good", ret.good_qty),
        ("rework", "return_rework", ret.rework_qty),
        ("scrap", "return_scrap", ret.scrap_qty),
        ("process_loss", "process_loss", ret.process_loss_qty),
    ]:
        if val > 0:
            db.add(
                LedgerEvent(
                    workshop_id=current_user.workshop_id,
                    challan_id=challan.id,
                    challan_item_id=item.id,
                    event_type=etype,
                    category=cat,
                    delta_qty=val,
                    input_unit=item.unit,
                    output_qty=ret.good_output_qty if cat == "good" else None,
                    output_unit=item.output_unit if cat == "good" else None,
                    actor_type="user",
                    actor_id=current_user.id,
                    actor_name=current_user.full_name,
                    reason=payload.notes or f"Recorded return ({cat})",
                    reference_type="return",
                    reference_id=ret.id,
                )
            )

    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="return_recorded",
        entity_type="return",
        entity_id=ret.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={
            "challan_number": challan.challan_number,
            "good_qty": ret.good_qty,
            "rework_qty": ret.rework_qty,
            "scrap_qty": ret.scrap_qty,
            "process_loss_qty": ret.process_loss_qty,
        },
    )

    workshop = db.query(Workshop).filter(Workshop.id == current_user.workshop_id).first()
    new_disputes = evaluate_challan_rules(db, challan, workshop)
    db.commit()
    return {
        "return_id": ret.id,
        "disputes_flagged": len(new_disputes),
        "reconciliation": compute_challan_reconciliation(db, challan),
    }


@router.post("/rework-transfer")
def transfer_rework(
    payload: ReworkTransferRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Move material OUT of rework and INTO good or scrap — never double-counting."""
    item = (
        db.query(ChallanItem)
        .join(Challan)
        .filter(ChallanItem.id == payload.challan_item_id, Challan.workshop_id == current_user.workshop_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Challan item not found.")

    rec = compute_item_reconciliation(db, item)
    if payload.qty > rec["rework"] + 0.0001:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot transfer {payload.qty} {item.unit}: only {rec['rework']} {item.unit} currently in Rework.",
        )

    event_type = "rework_to_good" if payload.target_category == "good" else "rework_to_scrap"
    db.add(
        LedgerEvent(
            workshop_id=current_user.workshop_id,
            challan_id=item.challan_id,
            challan_item_id=item.id,
            event_type=event_type,
            category="rework",
            delta_qty=-round(payload.qty, 4),
            input_unit=item.unit,
            actor_type="user",
            actor_id=current_user.id,
            actor_name=current_user.full_name,
            reason=f"Transferred from rework to {payload.target_category}: {payload.reason}",
        )
    )
    db.add(
        LedgerEvent(
            workshop_id=current_user.workshop_id,
            challan_id=item.challan_id,
            challan_item_id=item.id,
            event_type=event_type,
            category=payload.target_category,
            delta_qty=round(payload.qty, 4),
            input_unit=item.unit,
            actor_type="user",
            actor_id=current_user.id,
            actor_name=current_user.full_name,
            reason=f"Transferred from rework to {payload.target_category}: {payload.reason}",
        )
    )

    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type=event_type,
        entity_type="challan_item",
        entity_id=item.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={
            "qty": payload.qty,
            "unit": item.unit,
            "from_category": "rework",
            "to_category": payload.target_category,
            "reason": payload.reason,
        },
    )

    challan = db.query(Challan).filter(Challan.id == item.challan_id).first()
    workshop = db.query(Workshop).filter(Workshop.id == current_user.workshop_id).first()
    evaluate_challan_rules(db, challan, workshop)
    db.commit()
    return {
        "message": f"Transferred {payload.qty} {item.unit} from Rework to {payload.target_category.title()}.",
        "reconciliation": compute_challan_reconciliation(db, challan),
    }


@router.post("/correction")
def manual_correction(
    payload: ManualCorrectionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Apply an explicit, reasoned ledger correction (never silently modifies historical records)."""
    if abs(payload.delta_qty) < 0.0001:
        raise HTTPException(status_code=400, detail="Correction delta cannot be zero.")

    item = (
        db.query(ChallanItem)
        .join(Challan)
        .filter(ChallanItem.id == payload.challan_item_id, Challan.workshop_id == current_user.workshop_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Challan item not found.")

    rec = compute_item_reconciliation(db, item)
    if payload.category in ("good", "rework", "scrap", "process_loss"):
        if rec[payload.category] + payload.delta_qty < -0.0001:
            raise HTTPException(
                status_code=400,
                detail=f"Correction would make '{payload.category}' negative ({rec[payload.category] + payload.delta_qty:.2f}).",
            )

    ev = LedgerEvent(
        workshop_id=current_user.workshop_id,
        challan_id=item.challan_id,
        challan_item_id=item.id,
        event_type="variance_adjustment" if payload.category == "variance" else "correction",
        category=payload.category,
        delta_qty=round(payload.delta_qty, 4),
        input_unit=item.unit,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        reason=payload.reason.strip(),
    )
    db.add(ev)
    db.flush()

    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="manual_ledger_correction",
        entity_type="ledger_event",
        entity_id=ev.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={
            "challan_item_id": item.id,
            "category": payload.category,
            "delta_qty": payload.delta_qty,
            "unit": item.unit,
            "reason": payload.reason.strip(),
        },
    )

    challan = db.query(Challan).filter(Challan.id == item.challan_id).first()
    workshop = db.query(Workshop).filter(Workshop.id == current_user.workshop_id).first()
    evaluate_challan_rules(db, challan, workshop)
    db.commit()
    return {
        "message": "Manual correction appended to ledger and audit trail.",
        "reconciliation": compute_challan_reconciliation(db, challan),
    }
