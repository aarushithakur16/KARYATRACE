"""Evidence management and SHA-256 hash-chained Audit Log endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.audit import append_audit_log, verify_audit_chain
from app.auth import get_current_user
from app.database import get_db
from app.models import AuditLog, Challan, EvidenceFile, User
from app.schemas import AuditLogOut, EvidenceFileOut
from app.storage import get_storage, validate_and_save_upload

router = APIRouter(tags=["Evidence & Audit Trail"])


@router.get("/api/evidence", response_model=List[EvidenceFileOut])
def list_evidence(
    challan_id: Optional[int] = Query(None),
    file_type: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(EvidenceFile).filter(EvidenceFile.workshop_id == current_user.workshop_id)
    if challan_id:
        q = q.filter(EvidenceFile.challan_id == challan_id)
    if file_type and file_type != "all":
        q = q.filter(EvidenceFile.file_type == file_type)
    items = q.order_by(EvidenceFile.created_at.desc(), EvidenceFile.id.desc()).all()
    results = []
    for ev in items:
        out = EvidenceFileOut.model_validate(ev)
        out.challan_number = ev.challan.challan_number if ev.challan else None
        results.append(out)
    return results


@router.post("/api/evidence/upload", response_model=EvidenceFileOut, status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    file: UploadFile = File(...),
    challan_id: Optional[int] = Form(None),
    dispute_id: Optional[int] = Form(None),
    file_type: str = Form("challan_image"),
    caption: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if challan_id:
        ch = (
            db.query(Challan)
            .filter(Challan.id == challan_id, Challan.workshop_id == current_user.workshop_id)
            .first()
        )
        if not ch:
            raise HTTPException(status_code=404, detail="Challan not found.")
    else:
        ch = None

    if file_type not in ("challan_image", "return_image", "confirmation_photo", "dispute_evidence", "other"):
        file_type = "other"

    orig_name, stored_name, content_type, size_bytes, sha256_hex = await validate_and_save_upload(file)
    ev = EvidenceFile(
        workshop_id=current_user.workshop_id,
        challan_id=challan_id,
        dispute_id=dispute_id,
        file_type=file_type,
        original_filename=orig_name,
        stored_filename=stored_name,
        storage_backend="local",
        content_type=content_type,
        file_size_bytes=size_bytes,
        sha256_checksum=sha256_hex,
        uploaded_by_type="user",
        uploaded_by_name=current_user.full_name,
        caption=(caption or "").strip() or None,
    )
    db.add(ev)
    db.flush()

    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="evidence_uploaded",
        entity_type="evidence",
        entity_id=ev.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={
            "challan_number": ch.challan_number if ch else None,
            "filename": orig_name,
            "sha256": sha256_hex,
            "file_type": file_type,
        },
    )
    db.commit()
    db.refresh(ev)
    out = EvidenceFileOut.model_validate(ev)
    out.challan_number = ch.challan_number if ch else None
    return out


@router.get("/api/evidence/{evidence_id}/download")
def download_evidence(
    evidence_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.id == evidence_id, EvidenceFile.workshop_id == current_user.workshop_id)
        .first()
    )
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence file not found.")
    path = get_storage().load_path(ev.stored_filename)
    return FileResponse(path=str(path), media_type=ev.content_type, filename=ev.original_filename)


@router.get("/api/audit", response_model=List[AuditLogOut])
def list_audit_logs(
    entity_type: Optional[str] = Query(None),
    event_type: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog).filter(AuditLog.workshop_id == current_user.workshop_id)
    if entity_type and entity_type != "all":
        q = q.filter(AuditLog.entity_type == entity_type)
    if event_type and event_type != "all":
        q = q.filter(AuditLog.event_type == event_type)
    return q.order_by(AuditLog.sequence_number.desc()).limit(limit).all()


@router.get("/api/audit/verify")
def verify_audit_integrity(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return verify_audit_chain(db, current_user.workshop_id)
