"""SQLAlchemy ORM models for KaryaTrace."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Workshop(Base):
    __tablename__ = "workshops"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False)
    gstin = Column(String(20), nullable=True)
    address = Column(Text, nullable=True)
    city = Column(String(80), nullable=True)
    state = Column(String(80), nullable=True)
    phone = Column(String(30), nullable=True)
    email = Column(String(160), nullable=True)

    # Configurable tolerance rules
    process_loss_tolerance_pct = Column(Float, nullable=False, default=3.0)
    review_threshold_pct = Column(Float, nullable=False, default=5.0)
    dispute_threshold_pct = Column(Float, nullable=False, default=8.0)
    receipt_mismatch_tolerance_pct = Column(Float, nullable=False, default=1.0)
    conversion_tolerance_pct = Column(Float, nullable=False, default=3.0)
    late_days_grace = Column(Integer, nullable=False, default=1)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    users = relationship("User", back_populates="workshop", cascade="all, delete-orphan")
    job_workers = relationship("JobWorker", back_populates="workshop", cascade="all, delete-orphan")
    materials = relationship("Material", back_populates="workshop", cascade="all, delete-orphan")
    challans = relationship("Challan", back_populates="workshop", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="staff")  # admin | staff
    phone = Column(String(30), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("role IN ('admin', 'staff')", name="ck_users_role"),
    )

    workshop = relationship("Workshop", back_populates="users")


class JobWorker(Base):
    __tablename__ = "job_workers"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(160), nullable=False, index=True)
    contact_person = Column(String(120), nullable=True)
    phone = Column(String(30), nullable=True)
    email = Column(String(160), nullable=True)
    address = Column(Text, nullable=True)
    city = Column(String(80), nullable=True)
    state = Column(String(80), nullable=True)
    gstin = Column(String(20), nullable=True)
    capabilities = Column(Text, nullable=True)  # comma-separated e.g. "CNC Machining,Turning,Threading"
    notes = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    workshop = relationship("Workshop", back_populates="job_workers")
    challans = relationship("Challan", back_populates="worker")


class Material(Base):
    __tablename__ = "materials"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(50), nullable=False)
    name = Column(String(160), nullable=False, index=True)
    category = Column(String(80), nullable=True)  # e.g. Ferrous, Non-Ferrous, Fasteners, Textiles
    primary_unit = Column(String(20), nullable=False, default="kg")  # kg, pcs, m, g, L
    hsn_code = Column(String(20), nullable=True)
    standard_loss_pct = Column(Float, nullable=False, default=2.0)
    unit_cost_inr = Column(Float, nullable=False, default=0.0)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("workshop_id", "code", name="uq_material_workshop_code"),
        CheckConstraint("standard_loss_pct >= 0 AND standard_loss_pct <= 100", name="ck_material_loss_pct"),
    )

    workshop = relationship("Workshop", back_populates="materials")
    batches = relationship("MaterialBatch", back_populates="material", cascade="all, delete-orphan")
    conversion_rules = relationship("ConversionRule", back_populates="material")


class MaterialBatch(Base):
    __tablename__ = "material_batches"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = Column(Integer, ForeignKey("materials.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_number = Column(String(80), nullable=False, index=True)
    heat_number = Column(String(80), nullable=True)
    supplier_name = Column(String(160), nullable=True)
    quantity_received = Column(Float, nullable=False)
    quantity_available = Column(Float, nullable=False)
    unit = Column(String(20), nullable=False, default="kg")
    received_date = Column(Date, nullable=True)
    stage = Column(String(40), nullable=False, default="raw")  # raw | cutting | machining | plating | finishing | finished
    owner_type = Column(String(20), nullable=False, default="workshop")  # workshop | job_worker
    owner_name = Column(String(160), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("workshop_id", "batch_number", name="uq_batch_workshop_number"),
        CheckConstraint("quantity_received >= 0", name="ck_batch_qty_received"),
        CheckConstraint("quantity_available >= 0", name="ck_batch_qty_available"),
    )

    material = relationship("Material", back_populates="batches")


class ConversionRule(Base):
    __tablename__ = "conversion_rules"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = Column(Integer, ForeignKey("materials.id", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(160), nullable=False)
    process_type = Column(String(80), nullable=False)
    input_unit = Column(String(20), nullable=False, default="kg")
    output_unit = Column(String(20), nullable=False, default="pcs")
    # How many input units represent 1 output unit (e.g. 0.23 kg per 1 bolt)
    input_per_output_unit = Column(Float, nullable=False)
    expected_loss_pct = Column(Float, nullable=False, default=2.0)
    source_or_approval = Column(String(160), nullable=True, default="Workshop Engineering Spec")
    notes = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("input_per_output_unit > 0", name="ck_conversion_factor_pos"),
        CheckConstraint("expected_loss_pct >= 0 AND expected_loss_pct <= 100", name="ck_conversion_loss"),
    )

    material = relationship("Material", back_populates="conversion_rules")


class Challan(Base):
    __tablename__ = "challans"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    challan_number = Column(String(60), nullable=False, unique=True, index=True)
    worker_id = Column(Integer, ForeignKey("job_workers.id", ondelete="RESTRICT"), nullable=False, index=True)
    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    process_type = Column(String(100), nullable=False)
    status = Column(String(30), nullable=False, default="dispatched", index=True)
    dispatch_date = Column(Date, nullable=False)
    expected_return_date = Column(Date, nullable=False)
    actual_return_date = Column(Date, nullable=True)

    qr_token = Column(String(128), nullable=False, unique=True, index=True)
    qr_token_active = Column(Boolean, nullable=False, default=True)
    qr_token_created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    qr_expires_at = Column(DateTime(timezone=True), nullable=True)

    vehicle_number = Column(String(40), nullable=True)
    remarks = Column(Text, nullable=True)

    worker_confirmed_at = Column(DateTime(timezone=True), nullable=True)
    worker_confirmed_by = Column(String(120), nullable=True)
    worker_confirmation_note = Column(Text, nullable=True)

    idempotency_key = Column(String(120), nullable=True, unique=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'dispatched', 'received', 'partially_returned', 'reconciled', 'disputed', 'cancelled')",
            name="ck_challan_status",
        ),
    )

    workshop = relationship("Workshop", back_populates="challans")
    worker = relationship("JobWorker", back_populates="challans")
    items = relationship("ChallanItem", back_populates="challan", cascade="all, delete-orphan")
    returns = relationship("MaterialReturn", back_populates="challan", cascade="all, delete-orphan")
    ledger_events = relationship("LedgerEvent", back_populates="challan", cascade="all, delete-orphan")
    evidence_files = relationship("EvidenceFile", back_populates="challan", cascade="all, delete-orphan")
    disputes = relationship("Dispute", back_populates="challan", cascade="all, delete-orphan")


class ChallanItem(Base):
    __tablename__ = "challan_items"

    id = Column(Integer, primary_key=True, index=True)
    challan_id = Column(Integer, ForeignKey("challans.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = Column(Integer, ForeignKey("materials.id", ondelete="RESTRICT"), nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("material_batches.id", ondelete="SET NULL"), nullable=True)
    conversion_rule_id = Column(Integer, ForeignKey("conversion_rules.id", ondelete="SET NULL"), nullable=True)

    material_name_snapshot = Column(String(160), nullable=False)
    batch_number_snapshot = Column(String(80), nullable=True)

    dispatched_qty = Column(Float, nullable=False)
    unit = Column(String(20), nullable=False, default="kg")
    output_unit = Column(String(20), nullable=True)
    expected_output_qty = Column(Float, nullable=True)
    input_per_output_unit = Column(Float, nullable=True)
    expected_loss_pct = Column(Float, nullable=False, default=2.0)

    worker_received_qty = Column(Float, nullable=True)
    mismatch_reported = Column(Boolean, nullable=False, default=False)
    mismatch_reason = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("dispatched_qty > 0", name="ck_challan_item_qty_pos"),
        CheckConstraint("expected_loss_pct >= 0 AND expected_loss_pct <= 100", name="ck_challan_item_loss"),
    )

    challan = relationship("Challan", back_populates="items")
    material = relationship("Material")
    batch = relationship("MaterialBatch")
    conversion_rule = relationship("ConversionRule")
    returns = relationship("MaterialReturn", back_populates="challan_item", cascade="all, delete-orphan")
    ledger_events = relationship("LedgerEvent", back_populates="challan_item", cascade="all, delete-orphan")


class MaterialReturn(Base):
    __tablename__ = "returns"

    id = Column(Integer, primary_key=True, index=True)
    challan_id = Column(Integer, ForeignKey("challans.id", ondelete="CASCADE"), nullable=False, index=True)
    challan_item_id = Column(Integer, ForeignKey("challan_items.id", ondelete="CASCADE"), nullable=False, index=True)
    recorded_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    submitted_via = Column(String(20), nullable=False, default="dashboard")  # portal | dashboard
    worker_name_snapshot = Column(String(120), nullable=True)
    return_date = Column(Date, nullable=False)

    good_qty = Column(Float, nullable=False, default=0.0)
    good_output_qty = Column(Float, nullable=True)
    rework_qty = Column(Float, nullable=False, default=0.0)
    scrap_qty = Column(Float, nullable=False, default=0.0)
    process_loss_qty = Column(Float, nullable=False, default=0.0)

    unit = Column(String(20), nullable=False, default="kg")
    output_unit = Column(String(20), nullable=True)
    notes = Column(Text, nullable=True)
    idempotency_key = Column(String(120), nullable=True, unique=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("good_qty >= 0 AND rework_qty >= 0 AND scrap_qty >= 0 AND process_loss_qty >= 0", name="ck_return_non_neg"),
    )

    challan = relationship("Challan", back_populates="returns")
    challan_item = relationship("ChallanItem", back_populates="returns")


class LedgerEvent(Base):
    __tablename__ = "ledger_events"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    challan_id = Column(Integer, ForeignKey("challans.id", ondelete="CASCADE"), nullable=False, index=True)
    challan_item_id = Column(Integer, ForeignKey("challan_items.id", ondelete="CASCADE"), nullable=False, index=True)

    event_type = Column(String(40), nullable=False, index=True)
    # Categories: dispatched | good | rework | scrap | process_loss | variance
    category = Column(String(30), nullable=False, index=True)
    delta_qty = Column(Float, nullable=False)
    input_unit = Column(String(20), nullable=False, default="kg")
    output_qty = Column(Float, nullable=True)
    output_unit = Column(String(20), nullable=True)

    actor_type = Column(String(20), nullable=False, default="user")  # user | worker | system
    actor_id = Column(Integer, nullable=True)
    actor_name = Column(String(120), nullable=False)
    reason = Column(Text, nullable=True)

    reference_type = Column(String(40), nullable=True)
    reference_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    __table_args__ = (
        CheckConstraint(
            "category IN ('dispatched', 'good', 'rework', 'scrap', 'process_loss', 'variance')",
            name="ck_ledger_category",
        ),
    )

    challan = relationship("Challan", back_populates="ledger_events")
    challan_item = relationship("ChallanItem", back_populates="ledger_events")


class EvidenceFile(Base):
    __tablename__ = "evidence_files"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    challan_id = Column(Integer, ForeignKey("challans.id", ondelete="SET NULL"), nullable=True, index=True)
    return_id = Column(Integer, ForeignKey("returns.id", ondelete="SET NULL"), nullable=True)
    dispute_id = Column(Integer, ForeignKey("disputes.id", ondelete="SET NULL"), nullable=True)

    file_type = Column(String(40), nullable=False, default="other")
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False, unique=True)
    storage_backend = Column(String(20), nullable=False, default="local")
    content_type = Column(String(100), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    sha256_checksum = Column(String(64), nullable=False)

    uploaded_by_type = Column(String(20), nullable=False, default="user")
    uploaded_by_name = Column(String(120), nullable=False)
    caption = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    challan = relationship("Challan", back_populates="evidence_files")


class Dispute(Base):
    __tablename__ = "disputes"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    challan_id = Column(Integer, ForeignKey("challans.id", ondelete="CASCADE"), nullable=False, index=True)
    challan_item_id = Column(Integer, ForeignKey("challan_items.id", ondelete="SET NULL"), nullable=True)

    dispute_type = Column(String(40), nullable=False, index=True)
    # dispatch_mismatch | worker_receipt_mismatch | excess_process_loss | missing_returns | late_delivery | incorrect_conversion
    severity = Column(String(20), nullable=False, default="dispute")  # review | dispute
    status = Column(String(20), nullable=False, default="open", index=True)  # open | under_review | resolved | dismissed

    expected_value = Column(Float, nullable=True)
    actual_value = Column(Float, nullable=True)
    variance_value = Column(Float, nullable=True)
    variance_pct = Column(Float, nullable=True)
    unit = Column(String(20), nullable=True)
    threshold_applied = Column(Float, nullable=True)

    summary = Column(String(255), nullable=False)
    details = Column(Text, nullable=True)
    resolution_note = Column(Text, nullable=True)
    resolved_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("severity IN ('review', 'dispute')", name="ck_dispute_severity"),
        CheckConstraint("status IN ('open', 'under_review', 'resolved', 'rejected', 'dismissed')", name="ck_dispute_status"),
    )

    challan = relationship("Challan", back_populates="disputes")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    sequence_number = Column(Integer, nullable=False)

    event_type = Column(String(60), nullable=False, index=True)
    entity_type = Column(String(50), nullable=False, index=True)
    entity_id = Column(Integer, nullable=True)

    actor_type = Column(String(20), nullable=False, default="system")
    actor_id = Column(Integer, nullable=True)
    actor_name = Column(String(120), nullable=False)

    payload_json = Column(Text, nullable=False)
    prev_hash = Column(String(64), nullable=False)
    event_hash = Column(String(64), nullable=False, unique=True, index=True)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("workshop_id", "sequence_number", name="uq_audit_workshop_seq"),
        Index("ix_audit_entity", "entity_type", "entity_id"),
    )


# --- Phase 2: AI & Advanced Manufacturing Intelligence Models ---


class BatchLineage(Base):
    """Parent-child relational mapping for batch splitting, merging, and stage transformations."""

    __tablename__ = "batch_lineage"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_batch_id = Column(Integer, ForeignKey("material_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    child_batch_id = Column(Integer, ForeignKey("material_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    operation_type = Column(String(30), nullable=False, default="split")  # split | merge | process_transform
    stage_name = Column(String(60), nullable=True)
    quantity_transferred = Column(Float, nullable=False)
    unit = Column(String(20), nullable=False, default="kg")
    challan_id = Column(Integer, ForeignKey("challans.id", ondelete="SET NULL"), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("operation_type IN ('split', 'merge', 'process_transform')", name="ck_lineage_op_type"),
        CheckConstraint("quantity_transferred > 0", name="ck_lineage_qty_pos"),
    )

    parent_batch = relationship("MaterialBatch", foreign_keys=[parent_batch_id])
    child_batch = relationship("MaterialBatch", foreign_keys=[child_batch_id])


class MaterialVerification(Base):
    """Computer vision verification records (OpenCV / YOLO) linked to challan evidence."""

    __tablename__ = "material_verifications"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    challan_id = Column(Integer, ForeignKey("challans.id", ondelete="SET NULL"), nullable=True, index=True)
    challan_item_id = Column(Integer, ForeignKey("challan_items.id", ondelete="SET NULL"), nullable=True)
    evidence_file_id = Column(Integer, ForeignKey("evidence_files.id", ondelete="CASCADE"), nullable=False)

    annotated_filename = Column(String(255), nullable=True)
    material_category = Column(String(80), nullable=False, default="metal_components")
    reported_qty = Column(Float, nullable=True)
    detected_count = Column(Integer, nullable=False, default=0)
    confidence_score = Column(Float, nullable=False, default=0.0)
    detection_mode = Column(String(40), nullable=False, default="opencv_contour_demo")  # yolo | opencv_contour_demo
    model_name = Column(String(120), nullable=False, default="OpenCV Contour Estimator (Demo Mode)")
    mismatch_flagged = Column(Boolean, nullable=False, default=False)
    summary = Column(Text, nullable=False)
    detections_json = Column(Text, nullable=False, default="[]")

    human_confirmed = Column(Boolean, nullable=False, default=False)
    confirmed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class DelayPredictionLog(Base):
    """Persisted scikit-learn delay risk predictions for active challans."""

    __tablename__ = "delay_prediction_logs"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    challan_id = Column(Integer, ForeignKey("challans.id", ondelete="CASCADE"), nullable=False, index=True)

    predicted_return_date = Column(Date, nullable=False)
    delay_risk_category = Column(String(20), nullable=False)  # low | moderate | high
    delay_probability = Column(Float, nullable=False)
    contributing_factors_json = Column(Text, nullable=False, default="[]")
    recommended_action = Column(Text, nullable=False)
    model_version = Column(String(80), nullable=False)
    is_synthetic_model = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class DisputeExplanation(Base):
    """Explainable dispute analysis generated from deterministic reconciliation + rule/LLM layer."""

    __tablename__ = "dispute_explanations"

    id = Column(Integer, primary_key=True, index=True)
    workshop_id = Column(Integer, ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False, index=True)
    dispute_id = Column(Integer, ForeignKey("disputes.id", ondelete="CASCADE"), nullable=False, index=True)

    engine_used = Column(String(30), nullable=False, default="rule_based")  # rule_based | llm_assisted
    root_cause_stage = Column(String(80), nullable=False)
    explanation_summary = Column(Text, nullable=False)
    causes_json = Column(Text, nullable=False, default="[]")
    missing_evidence_json = Column(Text, nullable=False, default="[]")
    reconciliation_snapshot_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
