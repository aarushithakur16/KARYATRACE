"""Reports preview, CSV export, and PDF export endpoints."""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import User, Workshop
from app.reports import REPORT_TITLES, build_report_data, render_csv, render_pdf

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("/types")
def list_report_types():
    return [{"key": k, "title": v} for k, v in REPORT_TITLES.items()]


@router.get("/{report_type}")
def preview_report(
    report_type: str,
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    worker_id: Optional[int] = Query(None),
    material_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workshop = db.query(Workshop).filter(Workshop.id == current_user.workshop_id).first()
    try:
        title, headers, rows, metadata = build_report_data(
            db, workshop, report_type, start_date, end_date, worker_id, material_id, status
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"title": title, "headers": headers, "rows": rows, "metadata": metadata}


@router.get("/{report_type}/export")
def export_report(
    report_type: str,
    format: str = Query("csv", pattern="^(csv|pdf)$"),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    worker_id: Optional[int] = Query(None),
    material_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workshop = db.query(Workshop).filter(Workshop.id == current_user.workshop_id).first()
    try:
        title, headers, rows, metadata = build_report_data(
            db, workshop, report_type, start_date, end_date, worker_id, material_id, status
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    filename_base = f"karyatrace-{report_type}-{date.today().isoformat()}"
    if format == "csv":
        data = render_csv(headers, rows)
        return Response(
            content=data,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename_base}.csv"'},
        )
    data = render_pdf(title, headers, rows, metadata)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename_base}.pdf"'},
    )
