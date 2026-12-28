import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.core.permissions import require_admin
from app.models.technology import Technology, TechnologyDomain, InternRoleTrack
from app.models.user import User
from app.models.audit import AuditLog
from app.schemas.technology import (
    TechnologyCreate, TechnologyOut,
    DomainSubdomainCreate, DomainSubdomainOut,
    InternRoleTrackCreate, InternRoleTrackOut,
)

router = APIRouter(prefix="/technologies", tags=["Technologies, Domains & Intern Roles"])


def _ensure_domain_pair(db: Session, domain: str, subdomain: str, description: str = None) -> TechnologyDomain:
    d_clean = (domain or "General").strip()
    s_clean = (subdomain or "General").strip()
    existing = (
        db.query(TechnologyDomain)
        .filter(TechnologyDomain.domain.ilike(d_clean), TechnologyDomain.subdomain.ilike(s_clean))
        .first()
    )
    if existing:
        if not existing.is_active:
            existing.is_active = True
            db.commit()
            db.refresh(existing)
        return existing
    entry = TechnologyDomain(domain=d_clean, subdomain=s_clean, description=description)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


# =========================================================================
# 0. Technology Domains & Subdomains CRUD
# =========================================================================
@router.get("/domains", response_model=List[DomainSubdomainOut])
def list_technology_domains(db: Session = Depends(get_db)):
    """List all active Domain -> Subdomain pairs."""
    return (
        db.query(TechnologyDomain)
        .filter(TechnologyDomain.is_active == True)
        .order_by(TechnologyDomain.domain.asc(), TechnologyDomain.subdomain.asc())
        .all()
    )


@router.post("/domains", response_model=DomainSubdomainOut, status_code=status.HTTP_201_CREATED)
def create_technology_domain(
    dom_in: DomainSubdomainCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Admin endpoint: Create a new Domain & Subdomain (and optionally add initial technologies/skills under it)."""
    d_clean = dom_in.domain.strip()
    s_clean = dom_in.subdomain.strip()
    if not d_clean or not s_clean:
        raise HTTPException(status_code=400, detail="Both Domain and Subdomain are required.")

    entry = _ensure_domain_pair(db, d_clean, s_clean, dom_in.description.strip() if dom_in.description else None)

    added_skills = []
    for raw_skill in (dom_in.initial_skills or []):
        sk = raw_skill.strip()
        if not sk:
            continue
        existing_tech = db.query(Technology).filter(Technology.name.ilike(sk)).first()
        if not existing_tech:
            db.add(Technology(
                name=sk,
                category=entry.domain,
                subcategory=entry.subdomain,
                description=f"{entry.domain} — {entry.subdomain}",
            ))
            added_skills.append(sk)
    if added_skills:
        db.commit()

    db.add(AuditLog(
        user_id=current_user.id,
        user_email=current_user.email,
        action="TECH_DOMAIN_CREATED",
        ip_address=request.client.host if request.client else None,
        details=f"Admin {current_user.email} added Domain '{entry.domain}' -> Subdomain '{entry.subdomain}'"
        + (f" with skills: {', '.join(added_skills)}" if added_skills else ""),
    ))
    db.commit()
    return entry


@router.delete("/domains/{domain_id}")
def delete_technology_domain(
    domain_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    entry = db.query(TechnologyDomain).filter(TechnologyDomain.id == domain_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Domain/Subdomain entry not found")
    label = f"{entry.domain} / {entry.subdomain}"
    db.delete(entry)
    db.add(AuditLog(
        user_id=current_user.id,
        user_email=current_user.email,
        action="TECH_DOMAIN_DELETED",
        ip_address=request.client.host if request.client else None,
        details=f"Admin {current_user.email} removed Domain/Subdomain: {label}",
    ))
    db.commit()
    return {"message": f"Domain/Subdomain '{label}' deleted successfully."}


# =========================================================================
# 1. Technologies CRUD
# =========================================================================
@router.get("/", response_model=List[TechnologyOut])
def list_technologies(db: Session = Depends(get_db)):
    """List all active technologies ordered by Domain -> Subdomain -> Name."""
    return (
        db.query(Technology)
        .filter(Technology.is_active == True)
        .order_by(Technology.category.asc(), Technology.subcategory.asc(), Technology.name.asc())
        .all()
    )


@router.post("/", response_model=TechnologyOut, status_code=status.HTTP_201_CREATED)
def create_technology(
    tech_in: TechnologyCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Admin endpoint: Add a new technology under a Domain and Subdomain."""
    name_clean = tech_in.name.strip()
    domain_clean = (tech_in.category or "General").strip()
    subdomain_clean = (tech_in.subcategory or "General").strip()

    existing = db.query(Technology).filter(Technology.name.ilike(name_clean)).first()
    if existing:
        if not existing.is_active:
            existing.is_active = True
            existing.category = domain_clean
            existing.subcategory = subdomain_clean
            existing.description = tech_in.description or existing.description
            _ensure_domain_pair(db, domain_clean, subdomain_clean)
            db.commit()
            db.refresh(existing)
            return existing
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Technology '{name_clean}' already exists.",
        )

    _ensure_domain_pair(db, domain_clean, subdomain_clean)
    tech = Technology(
        name=name_clean,
        category=domain_clean,
        subcategory=subdomain_clean,
        description=tech_in.description.strip() if tech_in.description else None,
        icon=tech_in.icon or "code",
    )
    db.add(tech)
    db.commit()
    db.refresh(tech)

    db.add(AuditLog(
        user_id=current_user.id,
        user_email=current_user.email,
        action="TECH_CREATED",
        ip_address=request.client.host if request.client else None,
        details=f"Admin {current_user.email} added technology: {tech.name} ({tech.category} / {tech.subcategory})",
    ))
    db.commit()
    return tech


@router.delete("/{tech_id}")
def delete_technology(
    tech_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Admin endpoint: Remove a technology."""
    tech = db.query(Technology).filter(Technology.id == tech_id).first()
    if not tech:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Technology not found")

    tech_name = tech.name
    db.delete(tech)
    db.commit()

    db.add(AuditLog(
        user_id=current_user.id,
        user_email=current_user.email,
        action="TECH_DELETED",
        ip_address=request.client.host if request.client else None,
        details=f"Admin {current_user.email} removed technology: {tech_name}",
    ))
    db.commit()
    return {"message": f"Technology '{tech_name}' deleted successfully."}


# =========================================================================
# 2. Intern Role Tracks CRUD
# =========================================================================
@router.get("/intern-roles", response_model=List[InternRoleTrackOut])
def list_intern_roles(db: Session = Depends(get_db)):
    return db.query(InternRoleTrack).filter(InternRoleTrack.is_active == True).order_by(InternRoleTrack.id.asc()).all()


@router.post("/intern-roles", response_model=InternRoleTrackOut, status_code=status.HTTP_201_CREATED)
def create_intern_role(
    track_in: InternRoleTrackCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    title_clean = track_in.title.strip()
    existing = db.query(InternRoleTrack).filter(InternRoleTrack.title.ilike(title_clean)).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Intern role track '{title_clean}' already exists.",
        )

    track = InternRoleTrack(
        title=title_clean,
        domain=track_in.domain.strip(),
        subdomain=track_in.subdomain.strip() if track_in.subdomain else None,
        required_skills_json=json.dumps(track_in.required_skills),
        description=track_in.description.strip() if track_in.description else None,
        duration_months=track_in.duration_months or 3,
    )
    db.add(track)
    db.commit()
    db.refresh(track)

    db.add(AuditLog(
        user_id=current_user.id,
        user_email=current_user.email,
        action="INTERN_ROLE_CREATED",
        ip_address=request.client.host if request.client else None,
        details=f"Admin {current_user.email} created intern role: {track.title} ({track.domain})",
    ))
    db.commit()
    return track


@router.delete("/intern-roles/{role_id}")
def delete_intern_role(
    role_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    track = db.query(InternRoleTrack).filter(InternRoleTrack.id == role_id).first()
    if not track:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Intern role not found")

    title = track.title
    db.delete(track)
    db.commit()

    db.add(AuditLog(
        user_id=current_user.id,
        user_email=current_user.email,
        action="INTERN_ROLE_DELETED",
        ip_address=request.client.host if request.client else None,
        details=f"Admin {current_user.email} removed intern role: {title}",
    ))
    db.commit()
    return {"message": f"Intern role '{title}' deleted successfully."}
