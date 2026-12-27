"""Authentication, workshop profile, and user management endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.audit import append_audit_log
from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_admin,
    verify_password,
)
from app.database import get_db
from app.models import User, Workshop
from app.schemas import (
    LoginRequest,
    RegisterRequest,
    StaffCreateRequest,
    TokenResponse,
    UserOut,
    WorkshopOut,
    WorkshopUpdate,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication & Settings"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    workshop = Workshop(
        name=payload.workshop_name.strip(),
        city=payload.city,
        state=payload.state,
        gstin=payload.gstin,
        email=payload.email.lower(),
        phone=payload.phone,
    )
    db.add(workshop)
    db.flush()

    user = User(
        workshop_id=workshop.id,
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role="admin",
        phone=payload.phone,
    )
    db.add(user)
    db.flush()

    append_audit_log(
        db,
        workshop_id=workshop.id,
        event_type="workshop_registered",
        entity_type="workshop",
        entity_id=workshop.id,
        actor_type="user",
        actor_id=user.id,
        actor_name=user.full_name,
        payload={"workshop_name": workshop.name, "admin_email": user.email},
    )
    db.commit()
    db.refresh(user)
    db.refresh(workshop)

    token = create_access_token(user)
    return TokenResponse(access_token=token, user=user, workshop=workshop)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower(), User.is_active.is_(True)).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    workshop = db.query(Workshop).filter(Workshop.id == user.workshop_id).first()
    token = create_access_token(user)
    return TokenResponse(access_token=token, user=user, workshop=workshop)


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    workshop = db.query(Workshop).filter(Workshop.id == current_user.workshop_id).first()
    return {
        "user": UserOut.model_validate(current_user),
        "workshop": WorkshopOut.model_validate(workshop),
    }


@router.patch("/workshop", response_model=WorkshopOut)
def update_workshop(
    payload: WorkshopUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    workshop = db.query(Workshop).filter(Workshop.id == current_user.workshop_id).first()
    updates = payload.model_dump(exclude_unset=True)
    for key, val in updates.items():
        setattr(workshop, key, val)

    append_audit_log(
        db,
        workshop_id=workshop.id,
        event_type="workshop_settings_updated",
        entity_type="workshop",
        entity_id=workshop.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload=updates,
    )
    db.commit()
    db.refresh(workshop)
    return workshop


@router.get("/users", response_model=List[UserOut])
def list_users(current_user: User = Depends(require_admin), db: Session = Depends(get_db)):
    return (
        db.query(User)
        .filter(User.workshop_id == current_user.workshop_id)
        .order_by(User.created_at.asc())
        .all()
    )


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_staff_user(
    payload: StaffCreateRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email is already registered.")
    user = User(
        workshop_id=current_user.workshop_id,
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        phone=payload.phone,
    )
    db.add(user)
    db.flush()
    append_audit_log(
        db,
        workshop_id=current_user.workshop_id,
        event_type="user_created",
        entity_type="user",
        entity_id=user.id,
        actor_type="user",
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        payload={"email": user.email, "role": user.role},
    )
    db.commit()
    db.refresh(user)
    return user
