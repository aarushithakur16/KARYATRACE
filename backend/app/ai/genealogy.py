"""Material Genealogy Engine — parent-child batch splitting, merging, and graph traversal."""

from __future__ import annotations

from collections import deque
from datetime import date
from typing import Any, Dict, List, Optional, Set

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.audit import append_audit_log
from app.models import BatchLineage, MaterialBatch


def _batch_node(b: MaterialBatch) -> Dict[str, Any]:
    return {
        "id": b.id,
        "batch_number": b.batch_number,
        "material_id": b.material_id,
        "material_name": b.material.name if b.material else "",
        "heat_number": b.heat_number,
        "quantity_received": round(b.quantity_received, 2),
        "quantity_available": round(b.quantity_available, 2),
        "unit": b.unit,
        "stage": b.stage or "raw",
        "owner_type": b.owner_type or "workshop",
        "owner_name": b.owner_name or b.supplier_name or "Workshop",
        "received_date": b.received_date.isoformat() if b.received_date else None,
        "notes": b.notes,
    }


def split_batch(
    db: Session,
    *,
    workshop_id: int,
    parent_batch_id: int,
    child_batch_number: str,
    quantity: float,
    stage: str,
    owner_type: str,
    owner_name: str,
    operation_type: str = "split",
    notes: Optional[str] = None,
    actor_id: int,
    actor_name: str,
) -> Dict[str, Any]:
    parent = (
        db.query(MaterialBatch)
        .filter(MaterialBatch.id == parent_batch_id, MaterialBatch.workshop_id == workshop_id)
        .first()
    )
    if not parent:
        raise HTTPException(status_code=404, detail="Parent batch not found.")
    if quantity <= 0 or quantity > parent.quantity_available + 0.0001:
        raise HTTPException(
            status_code=400,
            detail=f"Split quantity ({quantity} {parent.unit}) exceeds available balance ({parent.quantity_available} {parent.unit}).",
        )

    dup = (
        db.query(MaterialBatch)
        .filter(MaterialBatch.workshop_id == workshop_id, MaterialBatch.batch_number == child_batch_number.strip())
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Batch number '{child_batch_number}' already exists.")

    parent.quantity_available = round(max(0.0, parent.quantity_available - quantity), 4)

    child = MaterialBatch(
        workshop_id=workshop_id,
        material_id=parent.material_id,
        batch_number=child_batch_number.strip(),
        heat_number=parent.heat_number,
        supplier_name=owner_name.strip(),
        quantity_received=round(quantity, 4),
        quantity_available=round(quantity, 4),
        unit=parent.unit,
        received_date=date.today(),
        stage=stage,
        owner_type=owner_type,
        owner_name=owner_name.strip(),
        notes=notes,
    )
    db.add(child)
    db.flush()

    edge = BatchLineage(
        workshop_id=workshop_id,
        parent_batch_id=parent.id,
        child_batch_id=child.id,
        operation_type=operation_type if operation_type in ("split", "process_transform") else "split",
        stage_name=stage.replace("_", " ").title(),
        quantity_transferred=round(quantity, 4),
        unit=parent.unit,
        notes=notes,
    )
    db.add(edge)
    db.flush()

    append_audit_log(
        db,
        workshop_id=workshop_id,
        event_type="batch_split",
        entity_type="material_batch",
        entity_id=child.id,
        actor_type="user",
        actor_id=actor_id,
        actor_name=actor_name,
        payload={
            "parent_batch": parent.batch_number,
            "child_batch": child.batch_number,
            "quantity": quantity,
            "unit": parent.unit,
            "stage": stage,
            "owner": owner_name,
        },
    )
    db.commit()
    return {"parent": _batch_node(parent), "child": _batch_node(child), "edge_id": edge.id}


def merge_batches(
    db: Session,
    *,
    workshop_id: int,
    sources: List[Dict[str, Any]],  # [{"batch_id": int, "quantity": float}]
    merged_batch_number: str,
    stage: str,
    owner_type: str,
    owner_name: str,
    notes: Optional[str] = None,
    actor_id: int,
    actor_name: str,
) -> Dict[str, Any]:
    if len(sources) < 2:
        raise HTTPException(status_code=400, detail="Select at least two source batches to merge.")

    dup = (
        db.query(MaterialBatch)
        .filter(MaterialBatch.workshop_id == workshop_id, MaterialBatch.batch_number == merged_batch_number.strip())
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Batch number '{merged_batch_number}' already exists.")

    parent_records: List[tuple[MaterialBatch, float]] = []
    total_qty = 0.0
    base_unit = None
    base_material_id = None

    for src in sources:
        b = (
            db.query(MaterialBatch)
            .filter(MaterialBatch.id == src["batch_id"], MaterialBatch.workshop_id == workshop_id)
            .first()
        )
        if not b:
            raise HTTPException(status_code=404, detail=f"Source batch {src['batch_id']} not found.")
        qty = float(src["quantity"])
        if qty <= 0 or qty > b.quantity_available + 0.0001:
            raise HTTPException(
                status_code=400,
                detail=f"Merge quantity ({qty}) exceeds available balance on {b.batch_number} ({b.quantity_available}).",
            )
        if base_unit is None:
            base_unit = b.unit
            base_material_id = b.material_id
        elif b.unit != base_unit:
            raise HTTPException(status_code=400, detail="All merged batches must share the same unit.")
        parent_records.append((b, qty))
        total_qty += qty

    heat_numbers = sorted({p.heat_number for p, _ in parent_records if p.heat_number})
    merged = MaterialBatch(
        workshop_id=workshop_id,
        material_id=base_material_id,
        batch_number=merged_batch_number.strip(),
        heat_number=", ".join(heat_numbers)[:80] if heat_numbers else None,
        supplier_name=owner_name.strip(),
        quantity_received=round(total_qty, 4),
        quantity_available=round(total_qty, 4),
        unit=base_unit or "kg",
        received_date=date.today(),
        stage=stage,
        owner_type=owner_type,
        owner_name=owner_name.strip(),
        notes=notes,
    )
    db.add(merged)
    db.flush()

    for parent, qty in parent_records:
        parent.quantity_available = round(max(0.0, parent.quantity_available - qty), 4)
        db.add(
            BatchLineage(
                workshop_id=workshop_id,
                parent_batch_id=parent.id,
                child_batch_id=merged.id,
                operation_type="merge",
                stage_name=stage.replace("_", " ").title(),
                quantity_transferred=round(qty, 4),
                unit=parent.unit,
                notes=notes,
            )
        )

    append_audit_log(
        db,
        workshop_id=workshop_id,
        event_type="batches_merged",
        entity_type="material_batch",
        entity_id=merged.id,
        actor_type="user",
        actor_id=actor_id,
        actor_name=actor_name,
        payload={
            "merged_batch": merged.batch_number,
            "sources": [{"batch": p.batch_number, "qty": q} for p, q in parent_records],
            "total_quantity": round(total_qty, 4),
            "unit": merged.unit,
        },
    )
    db.commit()
    return {"merged": _batch_node(merged)}


def get_workshop_genealogy_graph(db: Session, workshop_id: int, root_batch_id: Optional[int] = None) -> Dict[str, Any]:
    batches = (
        db.query(MaterialBatch)
        .filter(MaterialBatch.workshop_id == workshop_id)
        .order_by(MaterialBatch.id.asc())
        .all()
    )
    edges = (
        db.query(BatchLineage)
        .filter(BatchLineage.workshop_id == workshop_id)
        .order_by(BatchLineage.id.asc())
        .all()
    )

    batch_map = {b.id: b for b in batches}

    if root_batch_id is not None and root_batch_id in batch_map:
        # BFS both upstream (ancestors) and downstream (descendants)
        visited: Set[int] = {root_batch_id}
        q = deque([root_batch_id])
        while q:
            curr = q.popleft()
            for e in edges:
                if e.parent_batch_id == curr and e.child_batch_id not in visited:
                    visited.add(e.child_batch_id)
                    q.append(e.child_batch_id)
                if e.child_batch_id == curr and e.parent_batch_id not in visited:
                    visited.add(e.parent_batch_id)
                    q.append(e.parent_batch_id)
        batches = [b for b in batches if b.id in visited]
        edges = [e for e in edges if e.parent_batch_id in visited and e.child_batch_id in visited]

    nodes = [_batch_node(b) for b in batches]
    edge_list = [
        {
            "id": e.id,
            "parent_batch_id": e.parent_batch_id,
            "child_batch_id": e.child_batch_id,
            "operation_type": e.operation_type,
            "stage_name": e.stage_name,
            "quantity_transferred": round(e.quantity_transferred, 2),
            "unit": e.unit,
            "notes": e.notes,
            "created_at": e.created_at.isoformat(),
        }
        for e in edges
    ]
    return {"nodes": nodes, "edges": edge_list}
