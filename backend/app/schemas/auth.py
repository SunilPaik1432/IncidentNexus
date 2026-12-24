from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


RoleType = Literal["admin", "analyst", "viewer"]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)


class UserSummary(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: RoleType
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class UserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: RoleType = "analyst"
