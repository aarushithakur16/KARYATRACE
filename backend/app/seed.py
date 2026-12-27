"""Idempotent demonstration data seeder for KaryaTrace.

NOTE: Passwords are read from environment variables (DEMO_ADMIN_PASSWORD,
DEMO_STAFF_PASSWORD) or generated securely at first run and saved only to
the local ignored file `.demo_credentials.txt` so no secret is hardcoded in source.
"""

from __future__ import annotations

import logging
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.audit import append_audit_log
from app.auth import hash_password
from app.config import BACKEND_DIR, settings
from app.models import (
    BatchLineage,
    Challan,
    ChallanItem,
    ConversionRule,
    JobWorker,
    LedgerEvent,
    Material,
    MaterialBatch,
    MaterialReturn,
    User,
    Workshop,
)
from app.qr_utils import generate_qr_token
from app.reconciliation import evaluate_challan_rules

logger = logging.getLogger("karyatrace.seed")


def _resolve_demo_password(env_value: str, label: str) -> str:
    if env_value and env_value not in ("CHANGE_ME_DEMO_ADMIN_PASS", "CHANGE_ME_DEMO_STAFF_PASS"):
        return env_value
    return f"KT-{secrets.token_urlsafe(9)}"


def seed_database(db: Session) -> None:
    if not settings.SEED_DEMO_DATA:
        return
    if db.query(Workshop).first() is not None:
        seed_phase2_data(db)
        return

    logger.info("Seeding initial KaryaTrace demonstration workspace...")

    admin_password = _resolve_demo_password(settings.DEMO_ADMIN_PASSWORD, "admin")
    staff_password = _resolve_demo_password(settings.DEMO_STAFF_PASSWORD, "staff")

    creds_note = BACKEND_DIR / ".demo_credentials.txt"
    if not settings.DEMO_ADMIN_PASSWORD or settings.DEMO_ADMIN_PASSWORD.startswith("CHANGE_ME"):
        creds_note.write_text(
            f"KaryaTrace Local Demo Accounts (generated locally, ignored by git)\n"
            f"Admin: {settings.DEMO_ADMIN_EMAIL} / {admin_password}\n"
            f"Staff: {settings.DEMO_STAFF_EMAIL} / {staff_password}\n",
            encoding="utf-8",
        )
        logger.info("Generated local demo credentials at %s", creds_note)

    workshop = Workshop(
        name="Apex Precision Engineering Pvt. Ltd.",
        gstin="27AABCA4821M1Z5",
        address="Plot B-42, Chakan MIDC Phase II",
        city="Pune",
        state="Maharashtra",
        phone="+91 20 6712 4400",
        email="ops@apexprecision.in",
        process_loss_tolerance_pct=3.0,
        review_threshold_pct=5.0,
        dispute_threshold_pct=8.0,
        receipt_mismatch_tolerance_pct=1.0,
        conversion_tolerance_pct=3.0,
        late_days_grace=1,
    )
    db.add(workshop)
    db.flush()

    admin = User(
        workshop_id=workshop.id,
        full_name="Rajesh Kulkarni",
        email=settings.DEMO_ADMIN_EMAIL,
        password_hash=hash_password(admin_password),
        role="admin",
        phone="+91 98220 44120",
    )
    staff = User(
        workshop_id=workshop.id,
        full_name="Priya Deshmukh",
        email=settings.DEMO_STAFF_EMAIL,
        password_hash=hash_password(staff_password),
        role="staff",
        phone="+91 98220 44128",
    )
    db.add_all([admin, staff])
    db.flush()

    append_audit_log(
        db,
        workshop_id=workshop.id,
        event_type="workshop_initialized",
        entity_type="workshop",
        entity_id=workshop.id,
        actor_type="user",
        actor_id=admin.id,
        actor_name=admin.full_name,
        payload={"name": workshop.name, "city": workshop.city},
    )

    # Job Workers
    workers = [
        JobWorker(
            workshop_id=workshop.id,
            name="Shree Ganesh CNC Works",
            contact_person="Mahesh Patil",
            phone="+91 98500 12841",
            email="mahesh@ganeshcnc.in",
            address="Gala 14, Bhosari MIDC",
            city="Pune",
            state="Maharashtra",
            gstin="27AAHFS2911D1Z2",
            capabilities="CNC Machining, Turning, Threading, Bolt Manufacturing",
            notes="Primary CNC vendor for EN8 & SS304 turned fasteners.",
        ),
        JobWorker(
            workshop_id=workshop.id,
            name="Deccan Surface Finishing",
            contact_person="Sandeep Joshi",
            phone="+91 98901 66712",
            email="dispatch@deccansurface.in",
            address="Sector 7, Pimpri Industrial Area",
            city="Pune",
            state="Maharashtra",
            gstin="27AABCD8821K1Z8",
            capabilities="Zinc Plating, Electroplating, Anodising, Passivation",
            notes="Reliable 4-day turnaround for zinc & nickel plating.",
        ),
        JobWorker(
            workshop_id=workshop.id,
            name="Vishwakarma Metal Cutting",
            contact_person="Anil Sawant",
            phone="+91 97654 33190",
            email="anil@vishwakarmacutting.in",
            address="Plot G-18, Waluj MIDC",
            city="Chhatrapati Sambhajinagar",
            state="Maharashtra",
            gstin="27ABGPV1102C1Z9",
            capabilities="Laser Cutting, Sheet Shearing, Bending, Deburring",
            notes="Handles HR/CR sheet blanking batches.",
        ),
        JobWorker(
            workshop_id=workshop.id,
            name="Sahyadri Heat Treaters",
            contact_person="Vikram Shinde",
            phone="+91 94220 77832",
            email="plant@sahyadriht.in",
            address="MIDC Kupwad Block C",
            city="Sangli",
            state="Maharashtra",
            gstin="27AADCS9032N1Z4",
            capabilities="Heat Treatment, Tempering, Case Hardening, Shot Blasting",
            notes="ISO-certified furnace line.",
        ),
    ]
    db.add_all(workers)
    db.flush()

    # Materials
    m_steel = Material(
        workshop_id=workshop.id,
        code="RM-EN8-25",
        name="EN8 Round Steel Bar (25mm)",
        category="Ferrous",
        primary_unit="kg",
        hsn_code="7214",
        standard_loss_pct=3.5,
        description="Bright drawn EN8 carbon steel bar for CNC bolt & shaft machining.",
    )
    m_ss304 = Material(
        workshop_id=workshop.id,
        code="RM-SS304-FL",
        name="SS304 Machined Flanges",
        category="Stainless Steel",
        primary_unit="kg",
        hsn_code="7307",
        standard_loss_pct=1.5,
        description="Raw SS304 flange blanks queued for surface passivation and plating.",
    )
    m_sheet = Material(
        workshop_id=workshop.id,
        code="RM-CRCA-2MM",
        name="CRCA Mild Steel Sheet (2mm)",
        category="Sheet Metal",
        primary_unit="kg",
        hsn_code="7209",
        standard_loss_pct=5.0,
        description="Cold-rolled sheet coils for laser cut enclosure brackets.",
    )
    m_shaft = Material(
        workshop_id=workshop.id,
        code="RM-20MN-SH",
        name="20MnCr5 Gear Shaft Blanks",
        category="Alloy Steel",
        primary_unit="kg",
        hsn_code="7228",
        standard_loss_pct=2.0,
        description="Forged alloy steel shafts for case hardening and tempering.",
    )
    db.add_all([m_steel, m_ss304, m_sheet, m_shaft])
    db.flush()

    today = date.today()

    # Batches
    b_steel = MaterialBatch(
        workshop_id=workshop.id,
        material_id=m_steel.id,
        batch_number="EN8-2612-A1",
        heat_number="HT-99214",
        supplier_name="Bharat Alloy Steels",
        quantity_received=1200.0,
        quantity_available=900.0,
        unit="kg",
        received_date=today - timedelta(days=20),
    )
    b_ss = MaterialBatch(
        workshop_id=workshop.id,
        material_id=m_ss304.id,
        batch_number="SS304-2612-B4",
        heat_number="HT-44309",
        supplier_name="Jindal Precision Stockists",
        quantity_received=500.0,
        quantity_available=320.0,
        unit="kg",
        received_date=today - timedelta(days=15),
    )
    b_sheet = MaterialBatch(
        workshop_id=workshop.id,
        material_id=m_sheet.id,
        batch_number="CRCA-2611-C2",
        heat_number="HT-78102",
        supplier_name="Tata Steel Distribution",
        quantity_received=800.0,
        quantity_available=550.0,
        unit="kg",
        received_date=today - timedelta(days=25),
    )
    b_shaft = MaterialBatch(
        workshop_id=workshop.id,
        material_id=m_shaft.id,
        batch_number="20MN-2612-D1",
        heat_number="HT-61029",
        supplier_name="Kalyani Forgings Supply",
        quantity_received=400.0,
        quantity_available=260.0,
        unit="kg",
        received_date=today - timedelta(days=12),
    )
    db.add_all([b_steel, b_ss, b_sheet, b_shaft])
    db.flush()

    # Conversion Rules
    r_bolt = ConversionRule(
        workshop_id=workshop.id,
        material_id=m_steel.id,
        name="EN8 Steel to M16 Hex Bolt",
        process_type="CNC Machining",
        input_unit="kg",
        output_unit="pcs",
        input_per_output_unit=0.23,  # 160 bolts = 36.8 kg
        expected_loss_pct=3.5,
        notes="Standard finished bolt weight 230g per piece including turning allowance.",
    )
    r_bracket = ConversionRule(
        workshop_id=workshop.id,
        material_id=m_sheet.id,
        name="CRCA 2mm Sheet to Control Bracket",
        process_type="Laser Cutting",
        input_unit="kg",
        output_unit="pcs",
        input_per_output_unit=0.45,
        expected_loss_pct=5.0,
        notes="Includes nesting skeleton scrap.",
    )
    db.add_all([r_bolt, r_bracket])
    db.flush()

    # Helper to create challans cleanly with ledger events + audit logs
    def create_seeded_challan(
        number: str,
        worker: JobWorker,
        process_type: str,
        material: Material,
        batch: MaterialBatch,
        qty: float,
        dispatch_offset: int,
        return_offset: int,
        rule: ConversionRule | None = None,
        worker_confirmed: bool = True,
        received_qty: float | None = None,
        mismatch_reason: str | None = None,
        returns_spec: list[dict] | None = None,
        remarks: str = "",
    ) -> Challan:
        ch = Challan(
            workshop_id=workshop.id,
            challan_number=number,
            worker_id=worker.id,
            created_by_id=admin.id,
            process_type=process_type,
            status="dispatched",
            dispatch_date=today + timedelta(days=dispatch_offset),
            expected_return_date=today + timedelta(days=return_offset),
            qr_token=generate_qr_token(),
            qr_token_active=True,
            vehicle_number="MH-14-GH-4821",
            remarks=remarks,
            worker_confirmed_at=(
                datetime.now(timezone.utc) + timedelta(days=dispatch_offset, hours=3)
                if worker_confirmed
                else None
            ),
            worker_confirmed_by=worker.contact_person if worker_confirmed else None,
            worker_confirmation_note="Weighed on shop floor scale." if worker_confirmed else None,
        )
        db.add(ch)
        db.flush()

        exp_out = round(qty / rule.input_per_output_unit, 2) if rule else None
        item = ChallanItem(
            challan_id=ch.id,
            material_id=material.id,
            batch_id=batch.id,
            conversion_rule_id=rule.id if rule else None,
            material_name_snapshot=material.name,
            batch_number_snapshot=batch.batch_number,
            dispatched_qty=qty,
            unit=material.primary_unit,
            output_unit=rule.output_unit if rule else None,
            expected_output_qty=exp_out,
            input_per_output_unit=rule.input_per_output_unit if rule else None,
            expected_loss_pct=rule.expected_loss_pct if rule else material.standard_loss_pct,
            worker_received_qty=received_qty if worker_confirmed else None,
            mismatch_reported=bool(mismatch_reason),
            mismatch_reason=mismatch_reason,
        )
        db.add(item)
        db.flush()

        db.add(
            LedgerEvent(
                workshop_id=workshop.id,
                challan_id=ch.id,
                challan_item_id=item.id,
                event_type="dispatch",
                category="dispatched",
                delta_qty=qty,
                input_unit=material.primary_unit,
                actor_type="user",
                actor_id=admin.id,
                actor_name=admin.full_name,
                reason=f"Initial dispatch for {process_type}",
            )
        )
        append_audit_log(
            db,
            workshop_id=workshop.id,
            event_type="challan_created",
            entity_type="challan",
            entity_id=ch.id,
            actor_type="user",
            actor_id=admin.id,
            actor_name=admin.full_name,
            payload={
                "challan_number": number,
                "worker": worker.name,
                "material": material.name,
                "qty": qty,
                "unit": material.primary_unit,
            },
        )

        if returns_spec:
            for spec in returns_spec:
                ret = MaterialReturn(
                    challan_id=ch.id,
                    challan_item_id=item.id,
                    recorded_by_user_id=None if spec.get("via") == "portal" else staff.id,
                    submitted_via=spec.get("via", "portal"),
                    worker_name_snapshot=worker.contact_person,
                    return_date=today + timedelta(days=spec.get("day_offset", -1)),
                    good_qty=spec.get("good", 0.0),
                    good_output_qty=spec.get("good_output"),
                    rework_qty=spec.get("rework", 0.0),
                    scrap_qty=spec.get("scrap", 0.0),
                    process_loss_qty=spec.get("loss", 0.0),
                    unit=material.primary_unit,
                    output_unit=rule.output_unit if rule else None,
                    notes=spec.get("notes", ""),
                )
                db.add(ret)
                db.flush()
                for cat, etype, key in [
                    ("good", "return_good", "good"),
                    ("rework", "return_rework", "rework"),
                    ("scrap", "return_scrap", "scrap"),
                    ("process_loss", "process_loss", "loss"),
                ]:
                    val = spec.get(key, 0.0)
                    if val and val > 0:
                        db.add(
                            LedgerEvent(
                                workshop_id=workshop.id,
                                challan_id=ch.id,
                                challan_item_id=item.id,
                                event_type=etype,
                                category=cat,
                                delta_qty=val,
                                input_unit=material.primary_unit,
                                output_qty=spec.get("good_output") if cat == "good" else None,
                                output_unit=rule.output_unit if (cat == "good" and rule) else None,
                                actor_type="worker" if spec.get("via") == "portal" else "user",
                                actor_name=worker.contact_person or worker.name,
                                reason=spec.get("notes") or f"Partial return ({cat})",
                                reference_type="return",
                                reference_id=ret.id,
                            )
                        )
                append_audit_log(
                    db,
                    workshop_id=workshop.id,
                    event_type="return_recorded",
                    entity_type="return",
                    entity_id=ret.id,
                    actor_type="worker",
                    actor_name=worker.contact_person or worker.name,
                    payload={
                        "challan_number": number,
                        "good": spec.get("good", 0.0),
                        "rework": spec.get("rework", 0.0),
                        "scrap": spec.get("scrap", 0.0),
                        "process_loss": spec.get("loss", 0.0),
                    },
                )

        db.flush()
        evaluate_challan_rules(db, ch, workshop)
        return ch

    # 1. Exact prompt example: 100 kg steel -> 160 bolts (36.8 kg), 3.2 kg scrap, 2 kg rework, 58 kg pending
    create_seeded_challan(
        number="KT-2026-0001",
        worker=workers[0],
        process_type="CNC Machining",
        material=m_steel,
        batch=b_steel,
        qty=100.0,
        dispatch_offset=-5,
        return_offset=2,
        rule=r_bolt,
        received_qty=100.0,
        returns_spec=[
            {
                "via": "portal",
                "day_offset": -2,
                "good": 36.8,
                "good_output": 160,
                "rework": 2.0,
                "scrap": 3.2,
                "loss": 0.0,
                "notes": "First lot of 160 M16 hex bolts dispatched; 2 kg queued for re-threading.",
            }
        ],
        remarks="M16 hex bolts per drawing DWG-402-RevB.",
    )

    # 2. Fully reconciled plating job
    create_seeded_challan(
        number="KT-2026-0002",
        worker=workers[1],
        process_type="Zinc Plating",
        material=m_ss304,
        batch=b_ss,
        qty=80.0,
        dispatch_offset=-12,
        return_offset=-7,
        received_qty=80.0,
        returns_spec=[
            {
                "via": "portal",
                "day_offset": -8,
                "good": 78.8,
                "scrap": 0.2,
                "loss": 1.0,
                "notes": "Passivated and packed in corrosion-inhibitor bags.",
            }
        ],
        remarks="12-micron clear zinc passivation.",
    )

    # 3. Laser cutting with excess process loss -> automatically triggers dispute
    create_seeded_challan(
        number="KT-2026-0003",
        worker=workers[2],
        process_type="Laser Cutting",
        material=m_sheet,
        batch=b_sheet,
        qty=150.0,
        dispatch_offset=-10,
        return_offset=-3,
        rule=r_bracket,
        received_qty=150.0,
        returns_spec=[
            {
                "via": "portal",
                "day_offset": -4,
                "good": 112.5,
                "good_output": 250,
                "scrap": 12.0,
                "loss": 18.5,
                "notes": "Higher kerf & sheet rejection reported on lot 2.",
            }
        ],
        remarks="Control panel brackets — check scrap recovery.",
    )

    # 4. Worker receipt mismatch -> triggers worker_receipt_mismatch dispute
    create_seeded_challan(
        number="KT-2026-0004",
        worker=workers[3],
        process_type="Heat Treatment",
        material=m_shaft,
        batch=b_shaft,
        qty=140.0,
        dispatch_offset=-3,
        return_offset=4,
        received_qty=131.5,
        mismatch_reason="Bundle 4 missing 8.5 kg on gate weighbridge slip #WB-771.",
        remarks="Case harden to 58-62 HRC.",
    )

    # 5. Late / overdue unreturned job -> triggers late_delivery / missing_returns
    create_seeded_challan(
        number="KT-2026-0005",
        worker=workers[0],
        process_type="Turning & Grooving",
        material=m_steel,
        batch=b_steel,
        qty=200.0,
        dispatch_offset=-14,
        return_offset=-6,
        worker_confirmed=True,
        received_qty=200.0,
        remarks="Priority hydraulic spacer rings.",
    )

    # 6. Fresh dispatched job awaiting worker QR confirmation
    create_seeded_challan(
        number="KT-2026-0006",
        worker=workers[1],
        process_type="Surface Passivation",
        material=m_ss304,
        batch=b_ss,
        qty=100.0,
        dispatch_offset=0,
        return_offset=5,
        worker_confirmed=False,
        remarks="Awaiting QR gate receipt confirmation.",
    )

    # 7. Recent completed job for richer dashboard chart
    create_seeded_challan(
        number="KT-2026-0007",
        worker=workers[2],
        process_type="Sheet Shearing",
        material=m_sheet,
        batch=b_sheet,
        qty=100.0,
        dispatch_offset=-8,
        return_offset=-4,
        received_qty=100.0,
        returns_spec=[
            {
                "via": "dashboard",
                "day_offset": -5,
                "good": 95.5,
                "scrap": 3.0,
                "loss": 1.5,
                "notes": "Verified at incoming QC bench.",
            }
        ],
        remarks="Base plate shearing lot.",
    )

    db.commit()
    seed_phase2_data(db)
    logger.info("KaryaTrace demo dataset seeded successfully.")


def seed_phase2_data(db: Session) -> None:
    """Idempotently populate Phase 2 material valuations and batch genealogy on existing workshops."""
    workshop = db.query(Workshop).first()
    if not workshop:
        return

    # 1. Populate unit_cost_inr for materials that still have 0.0
    default_costs = {
        "RM-EN8-25": 95.0,       # INR 95 / kg
        "RM-SS304-FL": 285.0,   # INR 285 / kg
        "RM-CRCA-2MM": 78.0,    # INR 78 / kg
        "RM-20MN-SH": 132.0,    # INR 132 / kg
    }
    materials = db.query(Material).filter(Material.workshop_id == workshop.id).all()
    for m in materials:
        if (m.unit_cost_inr or 0.0) <= 0.0:
            m.unit_cost_inr = default_costs.get(m.code, 110.0)

    # 2. Seed multi-stage batch genealogy (Raw Steel -> Cutting -> CNC -> Plating -> Finished Bolts)
    if db.query(BatchLineage).filter(BatchLineage.workshop_id == workshop.id).first() is None:
        raw_batch = (
            db.query(MaterialBatch)
            .filter(MaterialBatch.workshop_id == workshop.id, MaterialBatch.batch_number == "EN8-2612-A1")
            .first()
        )
        m_steel = db.query(Material).filter(Material.workshop_id == workshop.id, Material.code == "RM-EN8-25").first()
        if raw_batch and m_steel:
            raw_batch.stage = "raw"
            raw_batch.owner_type = "workshop"
            raw_batch.owner_name = workshop.name

            today = date.today()
            cut_batch = MaterialBatch(
                workshop_id=workshop.id,
                material_id=m_steel.id,
                batch_number="EN8-2612-CUT-01",
                heat_number=raw_batch.heat_number,
                supplier_name=workshop.name,
                quantity_received=100.0,
                quantity_available=0.0,
                unit="kg",
                received_date=today - timedelta(days=6),
                stage="cutting",
                owner_type="job_worker",
                owner_name="Vishwakarma Metal Cutting",
                notes="100 kg sheared blanks from master EN8 heat HT-99214.",
            )
            cnc_batch = MaterialBatch(
                workshop_id=workshop.id,
                material_id=m_steel.id,
                batch_number="EN8-2612-CNC-01",
                heat_number=raw_batch.heat_number,
                supplier_name="Shree Ganesh CNC Works",
                quantity_received=96.0,
                quantity_available=58.0,
                unit="kg",
                received_date=today - timedelta(days=5),
                stage="machining",
                owner_type="job_worker",
                owner_name="Shree Ganesh CNC Works",
                notes="CNC turning & threading for M16 Hex Bolts.",
            )
            plate_batch = MaterialBatch(
                workshop_id=workshop.id,
                material_id=m_steel.id,
                batch_number="EN8-2612-PLT-01",
                heat_number=raw_batch.heat_number,
                supplier_name="Deccan Surface Finishing",
                quantity_received=36.8,
                quantity_available=0.0,
                unit="kg",
                received_date=today - timedelta(days=2),
                stage="plating",
                owner_type="job_worker",
                owner_name="Deccan Surface Finishing",
                notes="160 turned bolts (36.8 kg) sent for clear zinc passivation.",
            )
            finished_batch = MaterialBatch(
                workshop_id=workshop.id,
                material_id=m_steel.id,
                batch_number="EN8-2612-FIN-BOLTS",
                heat_number=raw_batch.heat_number,
                supplier_name=workshop.name,
                quantity_received=36.8,
                quantity_available=36.8,
                unit="kg",
                received_date=today - timedelta(days=1),
                stage="finished",
                owner_type="workshop",
                owner_name=workshop.name,
                notes="160 finished zinc-plated M16 Hex Bolts in QC-passed stores.",
            )
            db.add_all([cut_batch, cnc_batch, plate_batch, finished_batch])
            db.flush()

            db.add_all([
                BatchLineage(
                    workshop_id=workshop.id,
                    parent_batch_id=raw_batch.id,
                    child_batch_id=cut_batch.id,
                    operation_type="split",
                    stage_name="Cutting Workshop",
                    quantity_transferred=100.0,
                    unit="kg",
                    notes="Split 100 kg from master bar stock for blanking.",
                ),
                BatchLineage(
                    workshop_id=workshop.id,
                    parent_batch_id=cut_batch.id,
                    child_batch_id=cnc_batch.id,
                    operation_type="process_transform",
                    stage_name="CNC Machining",
                    quantity_transferred=96.0,
                    unit="kg",
                    notes="Transferred cut blanks to Shree Ganesh CNC Works.",
                ),
                BatchLineage(
                    workshop_id=workshop.id,
                    parent_batch_id=cnc_batch.id,
                    child_batch_id=plate_batch.id,
                    operation_type="split",
                    stage_name="Plating Workshop",
                    quantity_transferred=36.8,
                    unit="kg",
                    notes="First lot of 160 machined bolts routed for zinc plating.",
                ),
                BatchLineage(
                    workshop_id=workshop.id,
                    parent_batch_id=plate_batch.id,
                    child_batch_id=finished_batch.id,
                    operation_type="process_transform",
                    stage_name="Finished Bolts",
                    quantity_transferred=36.8,
                    unit="kg",
                    notes="Plating complete; received into finished goods store.",
                ),
            ])

    db.commit()
