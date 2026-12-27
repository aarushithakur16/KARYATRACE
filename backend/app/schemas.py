"""Pydantic v2 request and response schemas for KaryaTrace API."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# --- Auth & Users ---

class WorkshopOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    gstin: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    process_loss_tolerance_pct: float
    review_threshold_pct: float
    dispute_threshold_pct: float
    receipt_mismatch_tolerance_pct: float
    conversion_tolerance_pct: float
    late_days_grace: int
    created_at: datetime


class WorkshopUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=160)
    gstin: Optional[str] = Field(None, max_length=20)
    address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=80)
    state: Optional[str] = Field(None, max_length=80)
    phone: Optional[str] = Field(None, max_length=30)
    email: Optional[EmailStr] = None
    process_loss_tolerance_pct: Optional[float] = Field(None, ge=0, le=50)
    review_threshold_pct: Optional[float] = Field(None, ge=0, le=50)
    dispute_threshold_pct: Optional[float] = Field(None, ge=0, le=80)
    receipt_mismatch_tolerance_pct: Optional[float] = Field(None, ge=0, le=20)
    conversion_tolerance_pct: Optional[float] = Field(None, ge=0, le=30)
    late_days_grace: Optional[int] = Field(None, ge=0, le=60)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    full_name: str
    email: str
    role: str
    phone: Optional[str] = None
    is_active: bool
    created_at: datetime


class RegisterRequest(BaseModel):
    workshop_name: str = Field(..., min_length=2, max_length=160)
    city: Optional[str] = Field(None, max_length=80)
    state: Optional[str] = Field(None, max_length=80)
    gstin: Optional[str] = Field(None, max_length=20)
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = Field(None, max_length=30)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    workshop: WorkshopOut


class StaffCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = Field(None, max_length=30)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field("staff", pattern="^(admin|staff)$")


# --- Job Workers ---

class JobWorkerCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    contact_person: Optional[str] = Field(None, max_length=120)
    phone: Optional[str] = Field(None, max_length=30)
    email: Optional[str] = Field(None, max_length=160)
    address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=80)
    state: Optional[str] = Field(None, max_length=80)
    gstin: Optional[str] = Field(None, max_length=20)
    capabilities: Optional[str] = None
    notes: Optional[str] = None


class JobWorkerUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=160)
    contact_person: Optional[str] = Field(None, max_length=120)
    phone: Optional[str] = Field(None, max_length=30)
    email: Optional[str] = Field(None, max_length=160)
    address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=80)
    state: Optional[str] = Field(None, max_length=80)
    gstin: Optional[str] = Field(None, max_length=20)
    capabilities: Optional[str] = None
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class JobWorkerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    name: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    gstin: Optional[str] = None
    capabilities: Optional[str] = None
    notes: Optional[str] = None
    is_active: bool
    created_at: datetime
    active_challans: int = 0
    total_challans: int = 0
    open_disputes: int = 0
    total_dispatched_kg: float = 0.0
    total_pending_kg: float = 0.0


# --- Materials, Batches, Conversion Rules ---

class MaterialCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=2, max_length=160)
    category: Optional[str] = Field(None, max_length=80)
    primary_unit: str = Field("kg", min_length=1, max_length=20)
    hsn_code: Optional[str] = Field(None, max_length=20)
    standard_loss_pct: float = Field(2.0, ge=0, le=50)
    unit_cost_inr: float = Field(0.0, ge=0)
    description: Optional[str] = None


class MaterialUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=1, max_length=50)
    name: Optional[str] = Field(None, min_length=2, max_length=160)
    category: Optional[str] = Field(None, max_length=80)
    primary_unit: Optional[str] = Field(None, min_length=1, max_length=20)
    hsn_code: Optional[str] = Field(None, max_length=20)
    standard_loss_pct: Optional[float] = Field(None, ge=0, le=50)
    unit_cost_inr: Optional[float] = Field(None, ge=0)
    description: Optional[str] = None
    is_active: Optional[bool] = None


class MaterialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    code: str
    name: str
    category: Optional[str] = None
    primary_unit: str
    hsn_code: Optional[str] = None
    standard_loss_pct: float
    unit_cost_inr: float = 0.0
    description: Optional[str] = None
    is_active: bool
    created_at: datetime
    batch_count: int = 0
    available_qty: float = 0.0


class MaterialBatchCreate(BaseModel):
    material_id: int
    batch_number: str = Field(..., min_length=1, max_length=80)
    heat_number: Optional[str] = Field(None, max_length=80)
    supplier_name: Optional[str] = Field(None, max_length=160)
    quantity_received: float = Field(..., gt=0)
    unit: Optional[str] = Field(None, max_length=20)
    received_date: Optional[date] = None
    stage: str = "raw"
    owner_type: str = "workshop"
    owner_name: Optional[str] = None
    notes: Optional[str] = None


class MaterialBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    material_id: int
    material_name: Optional[str] = None
    batch_number: str
    heat_number: Optional[str] = None
    supplier_name: Optional[str] = None
    quantity_received: float
    quantity_available: float
    unit: str
    received_date: Optional[date] = None
    stage: str = "raw"
    owner_type: str = "workshop"
    owner_name: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


class ConversionRuleCreate(BaseModel):
    material_id: Optional[int] = None
    name: str = Field(..., min_length=2, max_length=160)
    process_type: str = Field(..., min_length=2, max_length=80)
    input_unit: str = Field("kg", min_length=1, max_length=20)
    output_unit: str = Field("pcs", min_length=1, max_length=20)
    input_per_output_unit: float = Field(..., gt=0)
    expected_loss_pct: float = Field(2.0, ge=0, le=50)
    source_or_approval: Optional[str] = Field("Workshop Engineering Spec", max_length=160)
    notes: Optional[str] = None


class ConversionRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    material_id: Optional[int] = None
    material_name: Optional[str] = None
    name: str
    process_type: str
    input_unit: str
    output_unit: str
    input_per_output_unit: float
    expected_loss_pct: float
    source_or_approval: Optional[str] = None
    notes: Optional[str] = None
    is_active: bool
    created_at: datetime


# --- Challans ---

class ChallanItemCreate(BaseModel):
    material_id: int
    batch_id: Optional[int] = None
    batch_number: Optional[str] = Field(None, max_length=80)
    conversion_rule_id: Optional[int] = None
    dispatched_qty: float = Field(..., gt=0)
    unit: Optional[str] = Field(None, max_length=20)
    output_unit: Optional[str] = Field(None, max_length=20)
    input_per_output_unit: Optional[float] = Field(None, gt=0)
    expected_loss_pct: Optional[float] = Field(None, ge=0, le=50)


class ChallanCreate(BaseModel):
    worker_id: int
    process_type: str = Field(..., min_length=2, max_length=100)
    dispatch_date: date
    expected_return_date: date
    vehicle_number: Optional[str] = Field(None, max_length=40)
    remarks: Optional[str] = None
    idempotency_key: Optional[str] = Field(None, max_length=120)
    items: List[ChallanItemCreate] = Field(..., min_length=1)

    @field_validator("expected_return_date")
    @classmethod
    def check_return_date(cls, v: date, info):
        dispatch = info.data.get("dispatch_date")
        if dispatch and v < dispatch:
            raise ValueError("Expected return date cannot be before dispatch date.")
        return v


class ChallanUpdate(BaseModel):
    process_type: Optional[str] = Field(None, min_length=2, max_length=100)
    expected_return_date: Optional[date] = None
    vehicle_number: Optional[str] = Field(None, max_length=40)
    remarks: Optional[str] = None
    status: Optional[str] = Field(None, pattern="^(draft|dispatched|cancelled)$")


class ChallanItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    challan_id: int
    material_id: int
    batch_id: Optional[int] = None
    conversion_rule_id: Optional[int] = None
    material_name_snapshot: str
    batch_number_snapshot: Optional[str] = None
    dispatched_qty: float
    unit: str
    output_unit: Optional[str] = None
    expected_output_qty: Optional[float] = None
    input_per_output_unit: Optional[float] = None
    expected_loss_pct: float
    worker_received_qty: Optional[float] = None
    mismatch_reported: bool
    mismatch_reason: Optional[str] = None


class ReturnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    challan_id: int
    challan_item_id: int
    submitted_via: str
    worker_name_snapshot: Optional[str] = None
    return_date: date
    good_qty: float
    good_output_qty: Optional[float] = None
    rework_qty: float
    scrap_qty: float
    process_loss_qty: float
    unit: str
    output_unit: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


class LedgerEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    challan_id: int
    challan_item_id: int
    event_type: str
    category: str
    delta_qty: float
    input_unit: str
    output_qty: Optional[float] = None
    output_unit: Optional[str] = None
    actor_type: str
    actor_name: str
    reason: Optional[str] = None
    created_at: datetime


class EvidenceFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    challan_id: Optional[int] = None
    challan_number: Optional[str] = None
    return_id: Optional[int] = None
    dispute_id: Optional[int] = None
    file_type: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    sha256_checksum: str
    uploaded_by_type: str
    uploaded_by_name: str
    caption: Optional[str] = None
    created_at: datetime


class DisputeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workshop_id: int
    challan_id: int
    challan_number: Optional[str] = None
    worker_name: Optional[str] = None
    challan_item_id: Optional[int] = None
    dispute_type: str
    severity: str
    status: str
    expected_value: Optional[float] = None
    actual_value: Optional[float] = None
    variance_value: Optional[float] = None
    variance_pct: Optional[float] = None
    unit: Optional[str] = None
    threshold_applied: Optional[float] = None
    summary: str
    details: Optional[str] = None
    resolution_note: Optional[str] = None
    resolved_by_name: Optional[str] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class DisputeResolveRequest(BaseModel):
    status: str = Field(..., pattern="^(under_review|resolved|rejected|dismissed)$")
    resolution_note: str = Field(..., min_length=5, max_length=1000)


# --- Worker Portal & Returns ---

class WorkerConfirmItemInput(BaseModel):
    challan_item_id: int
    received_qty: float = Field(..., ge=0)
    mismatch_reason: Optional[str] = Field(None, max_length=500)


class WorkerConfirmRequest(BaseModel):
    confirmed_by: str = Field(..., min_length=2, max_length=120)
    note: Optional[str] = Field(None, max_length=500)
    idempotency_key: Optional[str] = Field(None, max_length=120)
    items: List[WorkerConfirmItemInput] = Field(..., min_length=1)


class ReturnCreateRequest(BaseModel):
    challan_item_id: int
    return_date: Optional[date] = None
    good_qty: float = Field(0.0, ge=0)
    good_output_qty: Optional[float] = Field(None, ge=0)
    rework_qty: float = Field(0.0, ge=0)
    scrap_qty: float = Field(0.0, ge=0)
    process_loss_qty: float = Field(0.0, ge=0)
    submitted_by_name: Optional[str] = Field(None, max_length=120)
    notes: Optional[str] = Field(None, max_length=1000)
    idempotency_key: Optional[str] = Field(None, max_length=120)


# --- Reconciliation Actions ---

class ReworkTransferRequest(BaseModel):
    challan_item_id: int
    qty: float = Field(..., gt=0)
    target_category: str = Field(..., pattern="^(good|scrap)$")
    reason: str = Field(..., min_length=4, max_length=500)


class ManualCorrectionRequest(BaseModel):
    challan_item_id: int
    category: str = Field(..., pattern="^(good|rework|scrap|process_loss|variance)$")
    delta_qty: float
    reason: str = Field(..., min_length=6, max_length=1000)


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sequence_number: int
    event_type: str
    entity_type: str
    entity_id: Optional[int] = None
    actor_type: str
    actor_name: str
    payload_json: str
    prev_hash: str
    event_hash: str
    created_at: datetime


class GenericMessage(BaseModel):
    message: str
    data: Optional[Any] = None
