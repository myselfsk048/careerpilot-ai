from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .models import STATUSES

Status = Literal["saved", "applied", "screening", "interview", "offer", "rejected", "withdrawn"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Preferences(BaseModel):
    desired_roles: list[str] = Field(default_factory=list, max_length=10)
    locations: list[str] = Field(default_factory=list, max_length=10)
    remote_only: bool = False
    min_salary: int | None = Field(default=None, ge=0, le=100_000_000)


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    preferences: Preferences | None = None


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    preferences: dict
    created_at: datetime


class AuthOut(BaseModel):
    user: UserOut
    access_token: str


class ResumeTextIn(BaseModel):
    text: str = Field(min_length=80, max_length=60_000)
    name: str = Field(default="pasted-resume.txt", max_length=200)


class ResumeSummary(ORM):
    id: int
    filename: str
    years_experience: float
    skills: list[str]
    is_active: bool
    created_at: datetime
    score: int | None = None


class ResumeOut(ResumeSummary):
    analysis: dict
    embedding_model: str


class JobIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    company: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=20, max_length=30_000)
    location: str = Field(default="", max_length=200)
    remote: bool | None = None
    employment_type: str = Field(default="full-time", max_length=40)
    seniority: str | None = None
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    currency: str = Field(default="USD", max_length=8)
    url: str = Field(default="", max_length=500)
    source: str = Field(default="manual", max_length=60)

    @field_validator("url")
    @classmethod
    def _http_only(cls, v: str) -> str:
        if v and not v.lower().startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v

    @field_validator("seniority")
    @classmethod
    def _sen(cls, v):
        if v and v not in ("junior", "mid", "senior", "lead", "staff"):
            raise ValueError("seniority must be junior, mid, senior, lead or staff")
        return v


class JobOut(ORM):
    id: int
    owner_id: int | None
    title: str
    company: str
    location: str
    remote: bool
    employment_type: str
    seniority: str
    salary_min: int | None
    salary_max: int | None
    currency: str
    description: str
    required_skills: list[str]
    preferred_skills: list[str]
    min_years: float | None
    source: str
    url: str
    created_at: datetime


class ApplicationIn(BaseModel):
    job_id: int | None = None
    company: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=200)
    status: Status = "saved"
    notes: str = Field(default="", max_length=5000)
    next_action: str = Field(default="", max_length=200)
    next_action_at: datetime | None = None


class ApplicationPatch(BaseModel):
    status: Status | None = None
    notes: str | None = Field(default=None, max_length=5000)
    next_action: str | None = Field(default=None, max_length=200)
    next_action_at: datetime | None = None
    company: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=200)
    event_note: str = Field(default="", max_length=500)


class EventOut(ORM):
    id: int
    from_status: str | None
    to_status: str
    note: str
    created_at: datetime


class ApplicationOut(ORM):
    id: int
    job_id: int | None
    company: str
    title: str
    status: str
    notes: str
    applied_at: datetime | None
    next_action: str
    next_action_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


assert set(STATUSES) == set(Status.__args__)  # type: ignore[attr-defined]
