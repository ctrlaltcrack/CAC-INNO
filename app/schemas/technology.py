from typing import Optional, List
from pydantic import BaseModel, ConfigDict
from datetime import datetime


class DomainSubdomainCreate(BaseModel):
    domain: str
    subdomain: str
    description: Optional[str] = None
    initial_skills: Optional[List[str]] = None


class DomainSubdomainOut(BaseModel):
    id: int
    domain: str
    subdomain: str
    description: Optional[str] = None
    is_active: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TechnologyBase(BaseModel):
    name: str
    category: Optional[str] = "Web & Backend Frameworks"
    subcategory: Optional[str] = "General"
    description: Optional[str] = None
    icon: Optional[str] = "code"


class TechnologyCreate(TechnologyBase):
    pass


class TechnologyOut(TechnologyBase):
    id: int
    is_active: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class InternRoleTrackBase(BaseModel):
    title: str
    domain: str
    subdomain: Optional[str] = None
    required_skills: List[str] = []
    description: Optional[str] = None
    duration_months: Optional[int] = 3


class InternRoleTrackCreate(InternRoleTrackBase):
    pass


class InternRoleTrackOut(BaseModel):
    id: int
    title: str
    domain: str
    subdomain: Optional[str] = None
    required_skills_json: str
    description: Optional[str] = None
    duration_months: int
    is_active: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
