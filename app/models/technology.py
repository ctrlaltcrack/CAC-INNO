from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from app.database.base import Base


class TechnologyDomain(Base):
    """Represents a Domain and Subdomain hierarchy managed by Admin
    (e.g. Domain='Artificial Intelligence (AI)', Subdomain='Large Language Models (LLMs)').
    """
    __tablename__ = "technology_domains"

    id = Column(Integer, primary_key=True, index=True)
    domain = Column(String(100), index=True, nullable=False)
    subdomain = Column(String(100), index=True, nullable=False)
    description = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Technology(Base):
    __tablename__ = "technologies"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, index=True, nullable=False)
    category = Column(String(100), nullable=True)     # Domain, e.g. "Artificial Intelligence (AI)"
    subcategory = Column(String(100), nullable=True)  # Subdomain, e.g. "Large Language Models (LLMs)"
    description = Column(String(255), nullable=True)
    icon = Column(String(50), default="code")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class InternRoleTrack(Base):
    __tablename__ = "intern_role_tracks"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(100), unique=True, index=True, nullable=False)
    domain = Column(String(100), nullable=False)
    subdomain = Column(String(100), nullable=True)
    required_skills_json = Column(Text, default="[]")
    description = Column(Text, nullable=True)
    duration_months = Column(Integer, default=3)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
