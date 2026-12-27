"""Append-only audit trail with SHA-256 hash chaining.

NOTE: SHA-256 hash chaining provides tamper *evidence* (any modification or
deletion of a historical entry breaks subsequent hashes during verification).
It does NOT guarantee absolute immutability against someone with direct
database write access who recomputes the entire chain.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models import AuditLog

GENESIS_HASH = "0" * 64


def _canonical_json(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def compute_event_hash(
    *,
    workshop_id: int,
    sequence_number: int,
    event_type: str,
    entity_type: str,
    entity_id: Optional[int],
    actor_type: str,
    actor_name: str,
    payload_json: str,
    prev_hash: str,
    created_at_iso: str,
) -> str:
    material = "|".join(
        [
            str(workshop_id),
            str(sequence_number),
            event_type,
            entity_type,
            str(entity_id if entity_id is not None else ""),
            actor_type,
            actor_name,
            payload_json,
            prev_hash,
            created_at_iso,
        ]
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _format_ts(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def append_audit_log(
    db: Session,
    *,
    workshop_id: int,
    event_type: str,
    entity_type: str,
    entity_id: Optional[int],
    actor_type: str,
    actor_name: str,
    payload: Dict[str, Any],
    actor_id: Optional[int] = None,
) -> AuditLog:
    """Append a new hash-chained audit record inside the caller's DB transaction."""
    last = (
        db.query(AuditLog)
        .filter(AuditLog.workshop_id == workshop_id)
        .order_by(AuditLog.sequence_number.desc())
        .first()
    )
    next_seq = (last.sequence_number + 1) if last else 1
    prev_hash = last.event_hash if last else GENESIS_HASH

    created_at = datetime.now(timezone.utc).replace(microsecond=0)
    created_at_iso = _format_ts(created_at)
    payload_json = _canonical_json(payload)

    event_hash = compute_event_hash(
        workshop_id=workshop_id,
        sequence_number=next_seq,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_type=actor_type,
        actor_name=actor_name,
        payload_json=payload_json,
        prev_hash=prev_hash,
        created_at_iso=created_at_iso,
    )

    entry = AuditLog(
        workshop_id=workshop_id,
        sequence_number=next_seq,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_type=actor_type,
        actor_id=actor_id,
        actor_name=actor_name,
        payload_json=payload_json,
        prev_hash=prev_hash,
        event_hash=event_hash,
        created_at=created_at,
    )
    db.add(entry)
    db.flush()
    return entry


def verify_audit_chain(db: Session, workshop_id: int) -> Dict[str, Any]:
    """Verify the entire hash chain for a workshop and report any broken links."""
    entries: List[AuditLog] = (
        db.query(AuditLog)
        .filter(AuditLog.workshop_id == workshop_id)
        .order_by(AuditLog.sequence_number.asc())
        .all()
    )
    expected_prev = GENESIS_HASH
    expected_seq = 1
    broken_entries: List[Dict[str, Any]] = []

    for entry in entries:
        reasons = []
        if entry.sequence_number != expected_seq:
            reasons.append(f"Sequence gap: expected {expected_seq}, found {entry.sequence_number}")
        if entry.prev_hash != expected_prev:
            reasons.append("Previous hash link mismatch")

        recomputed = compute_event_hash(
            workshop_id=entry.workshop_id,
            sequence_number=entry.sequence_number,
            event_type=entry.event_type,
            entity_type=entry.entity_type,
            entity_id=entry.entity_id,
            actor_type=entry.actor_type,
            actor_name=entry.actor_name,
            payload_json=entry.payload_json,
            prev_hash=entry.prev_hash,
            created_at_iso=_format_ts(entry.created_at),
        )
        if entry.event_hash != recomputed:
            reasons.append("Stored event hash does not match recomputed SHA-256 digest")

        if reasons:
            broken_entries.append(
                {
                    "id": entry.id,
                    "sequence_number": entry.sequence_number,
                    "event_type": entry.event_type,
                    "reasons": reasons,
                }
            )
        expected_prev = entry.event_hash
        expected_seq = entry.sequence_number + 1

    return {
        "valid": len(broken_entries) == 0,
        "total_entries": len(entries),
        "head_hash": entries[-1].event_hash if entries else GENESIS_HASH,
        "broken_entries": broken_entries,
        "disclaimer": (
            "SHA-256 hash chaining provides tamper evidence for detecting altered or deleted "
            "records. It does not guarantee absolute immutability against privileged database "
            "administrators who could rewrite the entire chain."
        ),
    }
