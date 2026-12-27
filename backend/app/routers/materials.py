"""Material master, batches, and unit conversion rule endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.audit import append_audit_log
from app.auth import get_current_user
from app.database import get_db
from app.models import ConversionRule, Material, MaterialBatch, User
from app.schemas import (
    ConversionRuleCreate,
    ConversionRuleOut,
    MaterialBatchCreate,
    MaterialBatchOut,
    MaterialCreate,
    MaterialOut,
    MaterialUpdate,
)

router = APIRouter(prefix="/api/materials", tags=["Materials"])


def _enrich_material(m: Material) -> MaterialOut:
    out = MaterialOut.model_validate(m)
    out.batch_count = len(m.batches)
    out.available_qty = round(sum(b.quantity_available for b in m.batches), 2)
    return out


@router.get("", response_model=List[MaterialOut])
def list_materials(
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Material).filter(Material.workshop_id == current_user.workshop_id)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(or_(Material.name.ilike(term), Material.code.ilike(term), Material.hsn_code.ilike(term)))
    if category:
        q = q.filter(Material.category == category)
    return [_enrich_material(m) for m in q.order_by(Material.name.asc()).all()]


@router.post("", response_model=MaterialOut, status_code=status.HTTP_201_CREATED)
def create_material(
    payload: MaterialCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Material)
        .filter(Material.workshop_id == current_user.workshop_id, Material.code == payload.code.strip().upper())
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail=f"Material code '{payload.code}' already exists.")

    data = payload.model_dump()
    data["code"] = data["code"].strip().upper()
    material = Material(workshop_id=current_user.workshop_id, **data)
    db.add(material)
    db.flush()

    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="material_registered",
        entity_type="material",
        entity_id=material.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={"code": material.code, "name": material.name, "unit": material.primary_unit},
    )
    db.commit()
    db.refresh(material)
    return _enrich_material(material)


@router.patch("/{material_id}", response_model=MaterialOut)
def update_material(
    material_id: int,
    payload: MaterialUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    material = (
        db.query(Material)
        .filter(Material.id == material_id, Material.workshop_id == current_user.workshop_id)
        .first()
    )
    if not material:
        raise HTTPException(status_code=404, detail="Material not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(material, k, v)
    db.commit()
    db.refresh(material)
    return _enrich_material(material)


# --- Batches ---

@router.get("/batches", response_model=List[MaterialBatchOut])
def list_batches(
    material_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(MaterialBatch).filter(MaterialBatch.workshop_id == current_user.workshop_id)
    if material_id:
        q = q.filter(MaterialBatch.material_id == material_id)
    results = []
    for b in q.order_by(MaterialBatch.created_at.desc()).all():
        out = MaterialBatchOut.model_validate(b)
        out.material_name = b.material.name if b.material else None
        results.append(out)
    return results


@router.post("/batches", response_model=MaterialBatchOut, status_code=status.HTTP_201_CREATED)
def create_batch(
    payload: MaterialBatchCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    material = (
        db.query(Material)
        .filter(Material.id == payload.material_id, Material.workshop_id == current_user.workshop_id)
        .first()
    )
    if not material:
        raise HTTPException(status_code=404, detail="Material not found.")

    dup = (
        db.query(MaterialBatch)
        .filter(MaterialBatch.workshop_id == current_user.workshop_id, MaterialBatch.batch_number == payload.batch_number.strip())
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Batch '{payload.batch_number}' already exists.")

    batch = MaterialBatch(
        workshop_id=current_user.workshop_id,
        material_id=material.id,
        batch_number=payload.batch_number.strip(),
        heat_number=payload.heat_number,
        supplier_name=payload.supplier_name,
        quantity_received=payload.quantity_received,
        quantity_available=payload.quantity_received,
        unit=payload.unit or material.primary_unit,
        received_date=payload.received_date,
        notes=payload.notes,
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)
    out = MaterialBatchOut.model_validate(batch)
    out.material_name = material.name
    return out


# --- Conversion Rules ---

@router.get("/conversion-rules", response_model=List[ConversionRuleOut])
def list_conversion_rules(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rules = (
        db.query(ConversionRule)
        .filter(ConversionRule.workshop_id == current_user.workshop_id)
        .order_by(ConversionRule.name.asc())
        .all()
    )
    out = []
    for r in rules:
        ro = ConversionRuleOut.model_validate(r)
        ro.material_name = r.material.name if r.material else "Any Material"
        out.append(ro)
    return out


@router.post("/conversion-rules", response_model=ConversionRuleOut, status_code=status.HTTP_201_CREATED)
def create_conversion_rule(
    payload: ConversionRuleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.material_id:
        mat = (
            db.query(Material)
            .filter(Material.id == payload.material_id, Material.workshop_id == current_user.workshop_id)
            .first()
        )
        if not mat:
            raise HTTPException(status_code=404, detail="Referenced material not found.")

    rule = ConversionRule(workshop_id=current_user.workshop_id, **payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    ro = ConversionRuleOut.model_validate(rule)
    ro.material_name = rule.material.name if rule.material else "Any Material"
    return ro
