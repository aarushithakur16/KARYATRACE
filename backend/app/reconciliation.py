"""Deterministic material reconciliation engine and dispute detection rules.

Core Accounting Identity (in input unit):
    Dispatched = Good + Rework + Scrap + Process Loss + Pending + Variance

Rework is NEVER double-counted: when rework is converted to good (or scrap),
paired ledger events subtract from 'rework' and add to 'good' (or 'scrap').
Disputes are never auto-settled and quantities are never silently mutated.
"""

from __future__ import annotations

from datetime import date
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.audit import append_audit_log
from app.models import (
    Challan,
    ChallanItem,
    Dispute,
    LedgerEvent,
    Workshop,
)


def _r(value: float) -> float:
    return round(float(value or 0.0), 4)


def convert_output_to_input(output_qty: float, input_per_output_unit: Optional[float]) -> float:
    if not input_per_output_unit or input_per_output_unit <= 0:
        raise ValueError("Conversion factor (input_per_output_unit) must be positive.")
    return _r(output_qty * input_per_output_unit)


def convert_input_to_output(input_qty: float, input_per_output_unit: Optional[float]) -> Optional[float]:
    if not input_per_output_unit or input_per_output_unit <= 0:
        return None
    return _r(input_qty / input_per_output_unit)


def compute_item_reconciliation(db: Session, item: ChallanItem) -> Dict:
    events: List[LedgerEvent] = (
        db.query(LedgerEvent)
        .filter(LedgerEvent.challan_item_id == item.id)
        .order_by(LedgerEvent.created_at.asc(), LedgerEvent.id.asc())
        .all()
    )

    buckets = {
        "dispatched": 0.0,
        "good": 0.0,
        "rework": 0.0,
        "scrap": 0.0,
        "process_loss": 0.0,
        "variance": 0.0,
    }
    good_output_qty = 0.0

    for ev in events:
        if ev.category in buckets:
            buckets[ev.category] += float(ev.delta_qty or 0.0)
        if ev.category == "good" and ev.output_qty is not None:
            good_output_qty += float(ev.output_qty)

    # Fallback to item.dispatched_qty only if dispatch ledger event hasn't been created yet
    dispatched = _r(buckets["dispatched"] if buckets["dispatched"] > 0 else item.dispatched_qty)
    good = _r(max(0.0, buckets["good"]))
    rework = _r(max(0.0, buckets["rework"]))
    scrap = _r(max(0.0, buckets["scrap"]))
    process_loss = _r(max(0.0, buckets["process_loss"]))
    explicit_variance = _r(buckets["variance"])

    accounted = _r(good + rework + scrap + process_loss)
    balance_remaining = _r(dispatched - accounted - explicit_variance)

    if balance_remaining >= 0:
        pending = balance_remaining
        variance = explicit_variance
    else:
        # Over-return / excess beyond dispatched quantity surfaces in variance (negative)
        pending = 0.0
        variance = _r(explicit_variance + balance_remaining)

    formula_sum = _r(good + rework + scrap + process_loss + pending + variance)
    balanced = abs(dispatched - formula_sum) < 0.001

    loss_and_scrap = _r(scrap + process_loss)
    loss_pct = _r((loss_and_scrap / dispatched) * 100.0) if dispatched > 0 else 0.0

    # Derive piece/output equivalent if conversion rule exists
    derived_good_output = None
    if item.input_per_output_unit and item.input_per_output_unit > 0:
        derived_good_output = _r(good_output_qty) if good_output_qty > 0 else convert_input_to_output(good, item.input_per_output_unit)

    return {
        "challan_item_id": item.id,
        "challan_id": item.challan_id,
        "material_id": item.material_id,
        "material_name": item.material_name_snapshot,
        "batch_number": item.batch_number_snapshot,
        "unit": item.unit,
        "output_unit": item.output_unit,
        "input_per_output_unit": item.input_per_output_unit,
        "expected_output_qty": item.expected_output_qty,
        "expected_loss_pct": item.expected_loss_pct,
        "worker_received_qty": item.worker_received_qty,
        "dispatched": dispatched,
        "good": good,
        "good_output_qty": derived_good_output,
        "rework": rework,
        "scrap": scrap,
        "process_loss": process_loss,
        "pending": pending,
        "variance": variance,
        "accounted_total": accounted,
        "formula_sum": formula_sum,
        "balanced": balanced,
        "loss_pct": loss_pct,
        "event_count": len(events),
    }


def compute_challan_reconciliation(db: Session, challan: Challan) -> Dict:
    item_summaries = [compute_item_reconciliation(db, item) for item in challan.items]
    units = {s["unit"] for s in item_summaries}
    mixed_units = len(units) > 1

    totals = {
        "dispatched": _r(sum(s["dispatched"] for s in item_summaries)),
        "good": _r(sum(s["good"] for s in item_summaries)),
        "rework": _r(sum(s["rework"] for s in item_summaries)),
        "scrap": _r(sum(s["scrap"] for s in item_summaries)),
        "process_loss": _r(sum(s["process_loss"] for s in item_summaries)),
        "pending": _r(sum(s["pending"] for s in item_summaries)),
        "variance": _r(sum(s["variance"] for s in item_summaries)),
    }
    totals["formula_sum"] = _r(
        totals["good"] + totals["rework"] + totals["scrap"] + totals["process_loss"] + totals["pending"] + totals["variance"]
    )
    totals["balanced"] = abs(totals["dispatched"] - totals["formula_sum"]) < 0.001

    return {
        "challan_id": challan.id,
        "challan_number": challan.challan_number,
        "worker_id": challan.worker_id,
        "worker_name": challan.worker.name if challan.worker else None,
        "process_type": challan.process_type,
        "status": challan.status,
        "dispatch_date": challan.dispatch_date,
        "expected_return_date": challan.expected_return_date,
        "unit": next(iter(units)) if len(units) == 1 else "mixed",
        "mixed_units": mixed_units,
        "totals": totals,
        "items": item_summaries,
    }


def classify_variance(variance_pct: float, accepted_pct: float, review_pct: float, dispute_pct: float) -> Optional[str]:
    """Classify absolute percentage discrepancy into None (accepted), 'review', or 'dispute'."""
    mag = abs(variance_pct)
    if mag <= accepted_pct:
        return None
    if mag >= dispute_pct:
        return "dispute"
    if mag >= review_pct:
        return "review"
    # Between accepted tolerance and review threshold -> manager review so nothing silent slips through
    return "review"


def _upsert_open_dispute(
    db: Session,
    *,
    workshop_id: int,
    challan: Challan,
    challan_item_id: Optional[int],
    dispute_type: str,
    severity: str,
    expected_value: Optional[float],
    actual_value: Optional[float],
    variance_value: Optional[float],
    variance_pct: Optional[float],
    unit: Optional[str],
    threshold_applied: Optional[float],
    summary: str,
    details: str,
    actor_name: str = "KaryaTrace Rule Engine",
) -> Tuple[Dispute, bool]:
    existing = (
        db.query(Dispute)
        .filter(
            Dispute.challan_id == challan.id,
            Dispute.challan_item_id == challan_item_id,
            Dispute.dispute_type == dispute_type,
            Dispute.status.in_(["open", "under_review"]),
        )
        .first()
    )
    if existing:
        existing.severity = "dispute" if (existing.severity == "dispute" or severity == "dispute") else "review"
        existing.expected_value = expected_value
        existing.actual_value = actual_value
        existing.variance_value = variance_value
        existing.variance_pct = variance_pct
        existing.threshold_applied = threshold_applied
        existing.summary = summary
        existing.details = details
        db.flush()
        return existing, False

    dispute = Dispute(
        workshop_id=workshop_id,
        challan_id=challan.id,
        challan_item_id=challan_item_id,
        dispute_type=dispute_type,
        severity=severity,
        status="open",
        expected_value=expected_value,
        actual_value=actual_value,
        variance_value=variance_value,
        variance_pct=variance_pct,
        unit=unit,
        threshold_applied=threshold_applied,
        summary=summary,
        details=details,
    )
    db.add(dispute)
    db.flush()
    append_audit_log(
        db,
        workshop_id=workshop_id,
        event_type="dispute_flagged",
        entity_type="dispute",
        entity_id=dispute.id,
        actor_type="system",
        actor_name=actor_name,
        payload={
            "challan_number": challan.challan_number,
            "dispute_type": dispute_type,
            "severity": severity,
            "expected": expected_value,
            "actual": actual_value,
            "variance": variance_value,
            "variance_pct": variance_pct,
            "summary": summary,
        },
    )
    return dispute, True


def evaluate_challan_rules(db: Session, challan: Challan, workshop: Workshop, actor_name: str = "KaryaTrace Rule Engine") -> List[Dispute]:
    """Evaluate all automatic dispute checks against configurable workshop tolerances."""
    created_disputes: List[Dispute] = []
    any_dispute_severity = False

    today = date.today()
    for item in challan.items:
        rec = compute_item_reconciliation(db, item)

        # 1. Worker receipt mismatch
        if item.worker_received_qty is not None and item.dispatched_qty > 0:
            diff = _r(item.worker_received_qty - item.dispatched_qty)
            diff_pct = _r((diff / item.dispatched_qty) * 100.0)
            severity = classify_variance(
                diff_pct,
                accepted_pct=workshop.receipt_mismatch_tolerance_pct,
                review_pct=max(workshop.receipt_mismatch_tolerance_pct, 2.0),
                dispute_pct=max(workshop.receipt_mismatch_tolerance_pct * 2, 4.0),
            )
            if severity or item.mismatch_reported:
                final_sev = severity or "review"
                if final_sev == "dispute":
                    any_dispute_severity = True
                d, created = _upsert_open_dispute(
                    db,
                    workshop_id=workshop.id,
                    challan=challan,
                    challan_item_id=item.id,
                    dispute_type="worker_receipt_mismatch",
                    severity=final_sev,
                    expected_value=item.dispatched_qty,
                    actual_value=item.worker_received_qty,
                    variance_value=diff,
                    variance_pct=diff_pct,
                    unit=item.unit,
                    threshold_applied=workshop.receipt_mismatch_tolerance_pct,
                    summary=f"Receipt mismatch on {item.material_name_snapshot}: received {item.worker_received_qty} vs dispatched {item.dispatched_qty} {item.unit}",
                    details=item.mismatch_reason or f"Worker confirmed {item.worker_received_qty} {item.unit} ({diff:+.2f} {item.unit}, {diff_pct:+.2f}%).",
                    actor_name=actor_name,
                )
                if created:
                    created_disputes.append(d)

        # 2. Excess process loss (includes process_loss + scrap vs expected + tolerance)
        dispatched = rec["dispatched"]
        if dispatched > 0 and rec["process_loss"] > 0:
            actual_loss_pct = _r((rec["process_loss"] / dispatched) * 100.0)
            expected_loss = item.expected_loss_pct
            excess_pct = _r(actual_loss_pct - expected_loss)
            if excess_pct > workshop.process_loss_tolerance_pct:
                severity = "dispute" if actual_loss_pct >= workshop.dispute_threshold_pct else "review"
                if severity == "dispute":
                    any_dispute_severity = True
                d, created = _upsert_open_dispute(
                    db,
                    workshop_id=workshop.id,
                    challan=challan,
                    challan_item_id=item.id,
                    dispute_type="excess_process_loss",
                    severity=severity,
                    expected_value=_r(dispatched * expected_loss / 100.0),
                    actual_value=rec["process_loss"],
                    variance_value=_r(rec["process_loss"] - (dispatched * expected_loss / 100.0)),
                    variance_pct=excess_pct,
                    unit=item.unit,
                    threshold_applied=workshop.process_loss_tolerance_pct,
                    summary=f"Excess process loss on {item.material_name_snapshot}: {actual_loss_pct:.2f}% vs expected {expected_loss:.2f}%",
                    details=(
                        f"Recorded process loss of {rec['process_loss']} {item.unit} ({actual_loss_pct:.2f}%) exceeds "
                        f"expected {expected_loss:.2f}% + {workshop.process_loss_tolerance_pct:.2f}% tolerance."
                    ),
                    actor_name=actor_name,
                )
                if created:
                    created_disputes.append(d)

        # 3. Over-return / dispatch mismatch (negative variance means more returned than dispatched)
        if rec["variance"] < -0.001 and dispatched > 0:
            var_pct = _r((abs(rec["variance"]) / dispatched) * 100.0)
            any_dispute_severity = True
            d, created = _upsert_open_dispute(
                db,
                workshop_id=workshop.id,
                challan=challan,
                challan_item_id=item.id,
                dispute_type="dispatch_mismatch",
                severity="dispute",
                expected_value=dispatched,
                actual_value=rec["accounted_total"],
                variance_value=rec["variance"],
                variance_pct=var_pct,
                unit=item.unit,
                threshold_applied=0.0,
                summary=f"Returned total exceeds dispatched on {item.material_name_snapshot}",
                details=(
                    f"Accounted total ({rec['accounted_total']} {item.unit}) exceeds dispatched "
                    f"({dispatched} {item.unit}) by {abs(rec['variance'])} {item.unit}. Manual verification required."
                ),
                actor_name=actor_name,
            )
            if created:
                created_disputes.append(d)

        # 4. Incorrect conversion check (compare good_output_qty * factor vs recorded good_qty)
        if item.input_per_output_unit and rec["good_output_qty"] and rec["good"] > 0:
            expected_input_from_pieces = _r(rec["good_output_qty"] * item.input_per_output_unit)
            conv_diff = _r(rec["good"] - expected_input_from_pieces)
            conv_pct = _r((abs(conv_diff) / expected_input_from_pieces) * 100.0) if expected_input_from_pieces > 0 else 0.0
            if conv_pct > workshop.conversion_tolerance_pct:
                severity = "dispute" if conv_pct >= (workshop.conversion_tolerance_pct * 2) else "review"
                if severity == "dispute":
                    any_dispute_severity = True
                d, created = _upsert_open_dispute(
                    db,
                    workshop_id=workshop.id,
                    challan=challan,
                    challan_item_id=item.id,
                    dispute_type="incorrect_conversion",
                    severity=severity,
                    expected_value=expected_input_from_pieces,
                    actual_value=rec["good"],
                    variance_value=conv_diff,
                    variance_pct=conv_pct,
                    unit=item.unit,
                    threshold_applied=workshop.conversion_tolerance_pct,
                    summary=f"Conversion variance on {item.material_name_snapshot}: {rec['good_output_qty']} {item.output_unit or 'pcs'} weight mismatch",
                    details=(
                        f"{rec['good_output_qty']} {item.output_unit or 'pcs'} × {item.input_per_output_unit} {item.unit}/unit = "
                        f"{expected_input_from_pieces} {item.unit}, but {rec['good']} {item.unit} was recorded "
                        f"({conv_pct:.2f}% difference)."
                    ),
                    actor_name=actor_name,
                )
                if created:
                    created_disputes.append(d)

        # 5. Late delivery & missing returns check
        if (
            challan.status not in ("reconciled", "cancelled", "draft")
            and rec["pending"] > 0.001
            and challan.expected_return_date
        ):
            days_late = (today - challan.expected_return_date).days
            if days_late > workshop.late_days_grace:
                is_missing = days_late >= max(7, workshop.late_days_grace + 5) and rec["accounted_total"] == 0
                d_type = "missing_returns" if is_missing else "late_delivery"
                sev = "dispute" if is_missing or days_late >= 7 else "review"
                if sev == "dispute":
                    any_dispute_severity = True
                d, created = _upsert_open_dispute(
                    db,
                    workshop_id=workshop.id,
                    challan=challan,
                    challan_item_id=item.id,
                    dispute_type=d_type,
                    severity=sev,
                    expected_value=dispatched,
                    actual_value=rec["accounted_total"],
                    variance_value=_r(-rec["pending"]),
                    variance_pct=_r((rec["pending"] / dispatched) * 100.0) if dispatched > 0 else 0.0,
                    unit=item.unit,
                    threshold_applied=float(workshop.late_days_grace),
                    summary=(
                        f"Missing return ({days_late} days overdue) on {item.material_name_snapshot}"
                        if is_missing
                        else f"Late delivery ({days_late} days overdue) — {rec['pending']} {item.unit} pending"
                    ),
                    details=(
                        f"Expected return date was {challan.expected_return_date.isoformat()} "
                        f"(grace: {workshop.late_days_grace} day(s)). Pending quantity: {rec['pending']} {item.unit}."
                    ),
                    actor_name=actor_name,
                )
                if created:
                    created_disputes.append(d)

    # Update challan status based on current reconciliation and open disputes (never silently overwrite reconciled/cancelled)
    if challan.status not in ("cancelled", "draft"):
        challan_rec = compute_challan_reconciliation(db, challan)
        totals = challan_rec["totals"]
        open_high_disputes = (
            db.query(Dispute)
            .filter(
                Dispute.challan_id == challan.id,
                Dispute.status.in_(["open", "under_review"]),
                Dispute.severity == "dispute",
            )
            .count()
        )
        if any_dispute_severity or open_high_disputes > 0:
            challan.status = "disputed"
        elif totals["pending"] <= 0.001 and totals["rework"] <= 0.001:
            challan.status = "reconciled"
            if not challan.actual_return_date:
                challan.actual_return_date = date.today()
        elif (totals["good"] + totals["rework"] + totals["scrap"] + totals["process_loss"]) > 0.001:
            challan.status = "partially_returned"
        elif challan.worker_confirmed_at:
            challan.status = "received"
        else:
            challan.status = "dispatched"

    db.flush()
    return created_disputes
