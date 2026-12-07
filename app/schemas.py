from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Region = Literal["us-east", "us-west", "eu-west", "ap-south"]
Plan = Literal["nano-1gb", "standard-2gb", "standard-4gb"]
Status = Literal["running", "offline"]

LABEL_PATTERN = r"^[a-zA-Z0-9][a-zA-Z0-9_-]{2,63}$"


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    role: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class InstanceCreate(BaseModel):
    label: str = Field(pattern=LABEL_PATTERN)
    region: Region
    plan: Plan
    image: str = Field(default="ubuntu-22.04", max_length=64)


class InstanceUpdate(BaseModel):
    label: str = Field(pattern=LABEL_PATTERN)


class InstanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    label: str
    region: str
    plan: str
    image: str
    status: str
    owner_id: int
    created_at: datetime


class InstancePage(BaseModel):
    items: list[InstanceOut]
    total: int
    page: int
    page_size: int
