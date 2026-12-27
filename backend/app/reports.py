"""CSV and PDF report generation using Python csv and ReportLab."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.models import Challan, Dispute, JobWorker, MaterialReturn, Workshop
from app.reconciliation import compute_challan_reconciliation

REPORT_TITLES = {
    "challan_register": "Challan Register",
    "dispatch": "Material Dispatch Report",
    "returns": "Material Return Report",
    "pending": "Pending Material Outside Workshop",
    "scrap_loss": "Scrap & Process Loss Report",
    "worker_performance": "Job Worker Performance Report",
    "disputes": "Dispute & Discrepancy Report",
    "challan_history": "Complete Challan History",
}

FOREST = colors.HexColor("#315B48")
SAGE_LIGHT = colors.HexColor("#EEF3F0")
GRAPHITE = colors.HexColor("#343B38")
SECONDARY = colors.HexColor("#68736D")
BORDER = colors.HexColor("#DDE2DC")
CREAM = colors.HexColor("#F7F6F1")


def build_report_data(
    db: Session,
    workshop: Workshop,
    report_type: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    worker_id: Optional[int] = None,
    material_id: Optional[int] = None,
    status: Optional[str] = None,
) -> Tuple[str, List[str], List[List[str]], Dict]:
    """Return (title, headers, rows, metadata) for any supported report type."""
    title = REPORT_TITLES.get(report_type)
    if not title:
        raise ValueError(f"Unsupported report type: {report_type}")

    challan_q = db.query(Challan).filter(Challan.workshop_id == workshop.id)
    if start_date:
        challan_q = challan_q.filter(Challan.dispatch_date >= start_date)
    if end_date:
        challan_q = challan_q.filter(Challan.dispatch_date <= end_date)
    if worker_id:
        challan_q = challan_q.filter(Challan.worker_id == worker_id)
    if status and status != "all":
        challan_q = challan_q.filter(Challan.status == status)
    challans = challan_q.order_by(Challan.dispatch_date.desc(), Challan.id.desc()).all()
    if material_id:
        challans = [c for c in challans if any(i.material_id == material_id for i in c.items)]

    rows: List[List[str]] = []
    headers: List[str] = []

    if report_type == "challan_register":
        headers = ["Challan No.", "Dispatch Date", "Job Worker", "Process", "Vehicle", "Expected Return", "Worker Confirmed", "Status"]
        for c in challans:
            rows.append([
                c.challan_number,
                c.dispatch_date.isoformat(),
                c.worker.name if c.worker else "-",
                c.process_type,
                c.vehicle_number or "-",
                c.expected_return_date.isoformat(),
                "Yes" if c.worker_confirmed_at else "Pending",
                c.status.replace("_", " ").title(),
            ])

    elif report_type == "dispatch":
        headers = ["Challan No.", "Dispatch Date", "Job Worker", "Process", "Material", "Batch", "Qty", "Unit", "Expected Return", "Status"]
        for c in challans:
            for item in c.items:
                rows.append([
                    c.challan_number,
                    c.dispatch_date.isoformat(),
                    c.worker.name if c.worker else "-",
                    c.process_type,
                    item.material_name_snapshot,
                    item.batch_number_snapshot or "-",
                    f"{item.dispatched_qty:.2f}",
                    item.unit,
                    c.expected_return_date.isoformat(),
                    c.status.replace("_", " ").title(),
                ])

    elif report_type == "returns":
        headers = ["Return Date", "Challan No.", "Job Worker", "Via", "Good", "Rework", "Scrap", "Process Loss", "Unit", "Notes"]
        ret_q = db.query(MaterialReturn).join(Challan).filter(Challan.workshop_id == workshop.id)
        if start_date:
            ret_q = ret_q.filter(MaterialReturn.return_date >= start_date)
        if end_date:
            ret_q = ret_q.filter(MaterialReturn.return_date <= end_date)
        if worker_id:
            ret_q = ret_q.filter(Challan.worker_id == worker_id)
        for r in ret_q.order_by(MaterialReturn.return_date.desc(), MaterialReturn.id.desc()).all():
            rows.append([
                r.return_date.isoformat(),
                r.challan.challan_number,
                r.challan.worker.name if r.challan.worker else "-",
                r.submitted_via.title(),
                f"{r.good_qty:.2f}",
                f"{r.rework_qty:.2f}",
                f"{r.scrap_qty:.2f}",
                f"{r.process_loss_qty:.2f}",
                r.unit,
                (r.notes or "-")[:60],
            ])

    elif report_type == "pending":
        headers = ["Challan No.", "Job Worker", "Material", "Dispatched", "Accounted", "Pending", "Unit", "Expected Return", "Days Overdue", "Status"]
        today = date.today()
        for c in challans:
            rec = compute_challan_reconciliation(db, c)
            for item in rec["items"]:
                if item["pending"] > 0.001 and c.status not in ("cancelled", "draft"):
                    overdue = max(0, (today - c.expected_return_date).days)
                    rows.append([
                        c.challan_number,
                        c.worker.name if c.worker else "-",
                        item["material_name"],
                        f"{item['dispatched']:.2f}",
                        f"{item['accounted_total']:.2f}",
                        f"{item['pending']:.2f}",
                        item["unit"],
                        c.expected_return_date.isoformat(),
                        str(overdue),
                        c.status.replace("_", " ").title(),
                    ])

    elif report_type == "scrap_loss":
        headers = ["Challan No.", "Job Worker", "Material", "Dispatched", "Scrap", "Process Loss", "Total Loss %", "Expected %", "Unit", "Variance"]
        for c in challans:
            rec = compute_challan_reconciliation(db, c)
            for item in rec["items"]:
                rows.append([
                    c.challan_number,
                    c.worker.name if c.worker else "-",
                    item["material_name"],
                    f"{item['dispatched']:.2f}",
                    f"{item['scrap']:.2f}",
                    f"{item['process_loss']:.2f}",
                    f"{item['loss_pct']:.2f}%",
                    f"{item['expected_loss_pct']:.2f}%",
                    item["unit"],
                    f"{item['variance']:.2f}",
                ])

    elif report_type == "worker_performance":
        headers = ["Job Worker", "City", "Challans", "Reconciled", "Disputed", "Dispatched", "Good", "Rework", "Scrap+Loss", "Pending"]
        workers_q = db.query(JobWorker).filter(JobWorker.workshop_id == workshop.id)
        if worker_id:
            workers_q = workers_q.filter(JobWorker.id == worker_id)
        for w in workers_q.order_by(JobWorker.name.asc()).all():
            wc = [c for c in challans if c.worker_id == w.id]
            dispatched = good = rework = scrap_loss = pending = 0.0
            reconciled_cnt = disputed_cnt = 0
            for c in wc:
                if c.status == "reconciled":
                    reconciled_cnt += 1
                if c.status == "disputed":
                    disputed_cnt += 1
                t = compute_challan_reconciliation(db, c)["totals"]
                dispatched += t["dispatched"]
                good += t["good"]
                rework += t["rework"]
                scrap_loss += t["scrap"] + t["process_loss"]
                pending += t["pending"]
            rows.append([
                w.name,
                w.city or "-",
                str(len(wc)),
                str(reconciled_cnt),
                str(disputed_cnt),
                f"{dispatched:.2f}",
                f"{good:.2f}",
                f"{rework:.2f}",
                f"{scrap_loss:.2f}",
                f"{pending:.2f}",
            ])

    elif report_type == "disputes":
        headers = ["Dispute ID", "Challan No.", "Job Worker", "Type", "Severity", "Expected", "Actual", "Variance", "Status", "Summary"]
        dq = db.query(Dispute).join(Challan).filter(Dispute.workshop_id == workshop.id)
        if worker_id:
            dq = dq.filter(Challan.worker_id == worker_id)
        for d in dq.order_by(Dispute.created_at.desc()).all():
            rows.append([
                f"DSP-{d.id:04d}",
                d.challan.challan_number if d.challan else "-",
                d.challan.worker.name if d.challan and d.challan.worker else "-",
                d.dispute_type.replace("_", " ").title(),
                d.severity.title(),
                f"{d.expected_value:.2f}" if d.expected_value is not None else "-",
                f"{d.actual_value:.2f}" if d.actual_value is not None else "-",
                f"{d.variance_value:+.2f}" if d.variance_value is not None else "-",
                d.status.replace("_", " ").title(),
                d.summary[:60],
            ])

    elif report_type == "challan_history":
        headers = ["Challan No.", "Dispatch Date", "Job Worker", "Process", "Dispatched", "Good", "Rework", "Scrap", "Loss", "Pending", "Variance", "Status"]
        for c in challans:
            rec = compute_challan_reconciliation(db, c)
            t = rec["totals"]
            rows.append([
                c.challan_number,
                c.dispatch_date.isoformat(),
                c.worker.name if c.worker else "-",
                c.process_type,
                f"{t['dispatched']:.2f}",
                f"{t['good']:.2f}",
                f"{t['rework']:.2f}",
                f"{t['scrap']:.2f}",
                f"{t['process_loss']:.2f}",
                f"{t['pending']:.2f}",
                f"{t['variance']:.2f}",
                c.status.replace("_", " ").title(),
            ])

    metadata = {
        "report_type": report_type,
        "title": title,
        "workshop_name": workshop.name,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "row_count": len(rows),
        "filters": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
            "worker_id": worker_id,
        },
        "gst_note": "Future extension: GST/ITC-04 job-work register formatting will be added in a subsequent phase. This report does not constitute automatic GST filing.",
    }
    return title, headers, rows, metadata


def render_csv(headers: List[str], rows: List[List[str]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def render_pdf(title: str, headers: List[str], rows: List[List[str]], metadata: Dict) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"KaryaTrace - {title}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "KTTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        textColor=GRAPHITE,
        spaceAfter=2,
    )
    meta_style = ParagraphStyle(
        "KTMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        textColor=SECONDARY,
        spaceAfter=8,
    )
    cell_style = ParagraphStyle(
        "KTCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.2,
        textColor=GRAPHITE,
        leading=9,
    )
    head_style = ParagraphStyle(
        "KTHead",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.4,
        textColor=colors.white,
        leading=9,
    )
    note_style = ParagraphStyle(
        "KTNote",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=7.2,
        textColor=SECONDARY,
        spaceBefore=10,
    )

    story = [
        Paragraph(f"KaryaTrace  |  {title}", title_style),
        Paragraph(
            f"Workshop: {metadata['workshop_name']}   •   Generated: {metadata['generated_at']}   •   Records: {metadata['row_count']}",
            meta_style,
        ),
        Spacer(1, 3 * mm),
    ]

    if not rows:
        story.append(Paragraph("No records match the selected filters.", meta_style))
    else:
        table_data = [[Paragraph(h, head_style) for h in headers]]
        for row in rows:
            table_data.append([Paragraph(str(val), cell_style) for val in row])

        col_count = len(headers)
        avail_width = landscape(A4)[0] - 28 * mm
        col_widths = [avail_width / col_count] * col_count

        tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), FOREST),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CREAM]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(tbl)

    story.append(Paragraph(metadata["gst_note"], note_style))
    doc.build(story)
    return buffer.getvalue()
