from __future__ import annotations

from datetime import datetime
from typing import Dict, Optional

from pydantic import BaseModel, EmailStr, Field, model_validator


class MatchWeights(BaseModel):
    skill: float = Field(0.35, ge=0.0, le=1.0)
    semantic: float = Field(0.25, ge=0.0, le=1.0)
    experience: float = Field(0.20, ge=0.0, le=1.0)
    coverage: float = Field(0.10, ge=0.0, le=1.0)
    education: float = Field(0.10, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_sum(self) -> "MatchWeights":
        total = self.skill + self.semantic + self.experience + self.coverage + self.education
        if abs(total - 1.0) > 0.02:
            raise ValueError("Match weights must sum to 1.0 (within 0.02 tolerance).")
        return self


class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    company_name: Optional[str] = Field(default=None, max_length=150)
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserUpdateSettings(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    company_name: Optional[str] = Field(default=None, max_length=150)
    match_weights: Optional[MatchWeights] = None


class UserResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    company_name: Optional[str]
    is_active: bool
    match_weights: Dict[str, float]
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
