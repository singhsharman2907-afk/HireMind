from __future__ import annotations

import uuid
from typing import Tuple

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, hash_password, revoke_token_jti, verify_password
from app.models.models import DEFAULT_MATCH_WEIGHTS, User
from app.routers.deps import get_current_user, get_current_user_and_jti
from app.schemas.auth import TokenResponse, UserLogin, UserRegister, UserResponse, UserUpdateSettings
from app.services.audit import log_audit

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, request: Request, db: Session = Depends(get_db)):
    normalized_email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        company_name=payload.company_name.strip() if payload.company_name else None,
        hashed_password=hash_password(payload.password),
        match_weights=dict(DEFAULT_MATCH_WEIGHTS),
    )
    db.add(user)
    db.flush()

    log_audit(
        db,
        user_id=user.id,
        action="user_registered",
        resource_type="user",
        resource_id=user.id,
        details={"company_name": user.company_name or ""},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, jti=uuid.uuid4().hex)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    normalized_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    log_audit(
        db,
        user_id=user.id,
        action="user_logged_in",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    token = create_access_token(subject=user.id, jti=uuid.uuid4().hex)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/logout")
def logout(
    user_and_jti: Tuple[User, str] = Depends(get_current_user_and_jti),
    db: Session = Depends(get_db),
):
    user, jti = user_and_jti
    revoke_token_jti(jti)
    log_audit(db, user_id=user.id, action="user_logged_out", resource_type="user", resource_id=user.id)
    db.commit()
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.put("/settings", response_model=UserResponse)
def update_settings(
    payload: UserUpdateSettings,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.company_name is not None:
        current_user.company_name = payload.company_name.strip() or None
    if payload.match_weights is not None:
        current_user.match_weights = payload.match_weights.model_dump()

    log_audit(
        db,
        user_id=current_user.id,
        action="settings_updated",
        resource_type="user",
        resource_id=current_user.id,
        details={"updated_weights": payload.match_weights is not None},
    )
    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)
