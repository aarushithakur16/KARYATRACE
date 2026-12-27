"""Explainable Intelligent Dispute Resolution Service.

Architecture:
- Quantities, balances, and tolerances are computed deterministically from
  Phase 1 ledger events and challan records.
- AI / Rule-Based layer ONLY interprets evidence, pinpoints the divergence stage,
  and drafts structured human-readable explanations.
- Never mutates ledger quantities, never assigns financial liability, and never
  settles disputes automatically.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.models import BatchLineage, Challan, Dispute, DisputeExplanation
from app.reconciliation import compute_challan_reconciliation


def _identify_stage(dispute: Dispute) -> str:
    mapping = {
        "worker_receipt_mismatch": "Stage 2: Gate Receipt & Weighbridge Verification",
        "excess_process_loss": "Stage 3: External Processing & Scrap/Loss Reporting",
        "incorrect_conversion": "Stage 3: Output Piece-to-Weight Conversion",
        "dispatch_mismatch": "Stage 4: Return Reconciliation vs Dispatched Balance",
        "late_delivery": "Stage 4: Schedule & Turnaround Compliance",
        "missing_returns": "Stage 4: Unreturned Material Follow-up",
    }
    return mapping.get(dispute.dispute_type, "Material Lifecycle Review")


def _try_llm_narration(context_summary: str) -> str | None:
    """Optional external LLM narration if AI_LLM_API_KEY is configured."""
    if not settings.AI_LLM_API_KEY:
        return None
    try:
        import httpx

        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.AI_LLM_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.AI_LLM_MODEL,
                "temperature": 0.2,
                "max_tokens": 220,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are a manufacturing audit assistant. Summarize the factual material "
                            "discrepancy neutrally in 3 concise sentences without assigning blame or "
                            "altering any numbers."
                        ),
                    },
                    {"role": "user", "content": context_summary},
                ],
            },
            timeout=8.0,
        )
        if resp.status_code == 200:
            return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        return None
    return None


def explain_dispute(db: Session, workshop_id: int, dispute_id: int) -> Dict[str, Any]:
    dispute = (
        db.query(Dispute)
        .filter(Dispute.id == dispute_id, Dispute.workshop_id == workshop_id)
        .first()
    )
    if not dispute:
        raise HTTPException(status_code=404, detail="Dispute not found.")

    challan: Challan = dispute.challan
    rec = compute_challan_reconciliation(db, challan)
    totals = rec["totals"]

    primary_item = next((i for i in challan.items if i.id == dispute.challan_item_id), challan.items[0] if challan.items else None)

    principal_record = {
        "challan_number": challan.challan_number,
        "dispatch_date": challan.dispatch_date.isoformat(),
        "expected_return_date": challan.expected_return_date.isoformat(),
        "dispatched_qty": primary_item.dispatched_qty if primary_item else totals["dispatched"],
        "unit": primary_item.unit if primary_item else rec["unit"],
        "expected_loss_pct": primary_item.expected_loss_pct if primary_item else None,
        "conversion_factor": primary_item.input_per_output_unit if primary_item else None,
        "output_unit": primary_item.output_unit if primary_item else None,
    }

    worker_record = {
        "worker_name": challan.worker.name if challan.worker else "Unknown",
        "confirmed_at": challan.worker_confirmed_at.isoformat() if challan.worker_confirmed_at else None,
        "confirmed_by": challan.worker_confirmed_by,
        "worker_received_qty": primary_item.worker_received_qty if primary_item else None,
        "mismatch_reason": primary_item.mismatch_reason if primary_item else None,
        "returned_good": totals["good"],
        "returned_rework": totals["rework"],
        "returned_scrap": totals["scrap"],
        "reported_process_loss": totals["process_loss"],
        "pending": totals["pending"],
    }

    # Check supporting evidence & batch genealogy
    evidence_list = [
        {
            "id": ev.id,
            "filename": ev.original_filename,
            "file_type": ev.file_type,
            "uploaded_by": ev.uploaded_by_name,
            "created_at": ev.created_at.isoformat(),
        }
        for ev in challan.evidence_files
    ]

    missing_evidence: List[str] = []
    if not challan.worker_confirmed_at:
        missing_evidence.append("Worker QR gate receipt confirmation is missing.")
    if not any(e["file_type"] in ("challan_image", "confirmation_photo") for e in evidence_list):
        missing_evidence.append("No signed dispatch challan or weighbridge gate slip uploaded.")
    if dispute.dispute_type in ("excess_process_loss", "dispatch_mismatch") and not any(
        e["file_type"] == "return_image" for e in evidence_list
    ):
        missing_evidence.append("No return lot or scrap weighment photograph uploaded.")

    lineage_links = 0
    if primary_item and primary_item.batch_id:
        lineage_links = (
            db.query(BatchLineage)
            .filter(
                (BatchLineage.parent_batch_id == primary_item.batch_id)
                | (BatchLineage.child_batch_id == primary_item.batch_id)
            )
            .count()
        )

    stage = _identify_stage(dispute)
    causes: List[str] = []
    if dispute.dispute_type == "worker_receipt_mismatch":
        causes.append(
            f"Worker logged {worker_record['worker_received_qty']} {principal_record['unit']} at gate vs "
            f"{principal_record['dispatched_qty']} {principal_record['unit']} dispatched."
        )
        causes.append("Possible weighbridge calibration drift or transit bundle shortage.")
    elif dispute.dispute_type == "excess_process_loss":
        causes.append(
            f"Reported process loss ({totals['process_loss']} {rec['unit']}) exceeded expected "
            f"{principal_record['expected_loss_pct']}% + workshop tolerance ({dispute.threshold_applied}%)."
        )
        causes.append("Possible unrecovered turning chips, higher kerf waste, or unseparated scrap.")
    elif dispute.dispute_type == "incorrect_conversion":
        causes.append("Finished piece count multiplied by standard unit weight differs from recorded good weight.")
        causes.append("Verify whether batch bar diameter/wall thickness varied from standard conversion rule.")
    elif dispute.dispute_type in ("late_delivery", "missing_returns"):
        causes.append(
            f"Expected return was {challan.expected_return_date.isoformat()}, with {totals['pending']} {rec['unit']} still pending."
        )
    else:
        causes.append(dispute.details or dispute.summary)

    rule_summary = (
        f"Divergence isolated at {stage}. "
        f"Principal dispatched {totals['dispatched']} {rec['unit']}; deterministic ledger shows "
        f"Good={totals['good']}, Rework={totals['rework']}, Scrap={totals['scrap']}, "
        f"Process Loss={totals['process_loss']}, Pending={totals['pending']} (Variance={totals['variance']}). "
        f"Review supporting evidence before recording a manual commercial resolution."
    )

    llm_text = _try_llm_narration(rule_summary + " Causes: " + "; ".join(causes))
    engine_used = "llm_assisted" if llm_text else "rule_based"
    final_summary = llm_text or rule_summary

    # Persist latest explanation
    db.add(
        DisputeExplanation(
            workshop_id=workshop_id,
            dispute_id=dispute.id,
            engine_used=engine_used,
            root_cause_stage=stage,
            explanation_summary=final_summary,
            causes_json=json.dumps(causes),
            missing_evidence_json=json.dumps(missing_evidence),
            reconciliation_snapshot_json=json.dumps(totals),
        )
    )
    db.commit()

    return {
        "dispute_id": dispute.id,
        "challan_id": challan.id,
        "challan_number": challan.challan_number,
        "dispute_type": dispute.dispute_type,
        "severity": dispute.severity,
        "status": dispute.status,
        "engine_used": engine_used,
        "root_cause_stage": stage,
        "explanation_summary": final_summary,
        "possible_causes": causes,
        "missing_evidence": missing_evidence,
        "principal_record": principal_record,
        "worker_record": worker_record,
        "reconciliation_totals": totals,
        "evidence_files": evidence_list,
        "genealogy_links_count": lineage_links,
        "governance_note": (
            "Advisory analysis only. KaryaTrace never auto-settles disputes, alters ledger quantities, "
            "or assigns financial liability."
        ),
    }
