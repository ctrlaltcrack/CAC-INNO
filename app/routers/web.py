import json
from typing import Optional
from fastapi import APIRouter, Request, Depends, HTTPException, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.core.permissions import get_current_user_optional
from app.routers.auth import is_ceo_account
from app.models.content import Service, Industry, PortfolioProject, Enquiry
from app.models.client_project import (
    Client, Project, Milestone, Task, TaskComment,
    Notification, Invoice, SupportTicket, ProjectDocument, ProjectMessage
)
from app.models.ai import AIAgent, KnowledgeBase, KBDocument, AIUsageLog
from app.models.intern import InternBatch, InternTask, InternSubmission
from app.models.audit import AuditLog
from app.models.user import User, Role
from app.models.technology import Technology, TechnologyDomain, InternRoleTrack

router = APIRouter(tags=["Web Pages"])
templates = Jinja2Templates(directory="app/templates")

def from_json(val):
    if not val:
        return []
    try:
        return json.loads(val)
    except Exception:
        return [val]

templates.env.filters["from_json"] = from_json
templates.env.globals["is_ceo_account"] = is_ceo_account

@router.get("/", response_class=HTMLResponse)
def index(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    services = db.query(Service).filter(Service.is_active == True).order_by(Service.display_order.asc()).limit(6).all()
    industries = db.query(Industry).filter(Industry.is_active == True).order_by(Industry.display_order.asc()).all()
    featured_projects = db.query(PortfolioProject).filter(PortfolioProject.is_featured == True).limit(3).all()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "user": user,
            "services": services,
            "industries": industries,
            "portfolio": featured_projects
        }
    )

@router.get("/about", response_class=HTMLResponse)
def about(request: Request, user: User = Depends(get_current_user_optional)):
    return templates.TemplateResponse(request=request, name="about.html", context={"user": user})

@router.get("/services", response_class=HTMLResponse)
def services_page(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    services = db.query(Service).filter(Service.is_active == True).order_by(Service.display_order.asc()).all()
    return templates.TemplateResponse(request=request, name="services.html", context={"user": user, "services": services})

@router.get("/industries", response_class=HTMLResponse)
def industries_page(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    industries = db.query(Industry).filter(Industry.is_active == True).order_by(Industry.display_order.asc()).all()
    return templates.TemplateResponse(request=request, name="industries.html", context={"user": user, "industries": industries})

@router.get("/products", response_class=HTMLResponse)
def products_page(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    agents = db.query(AIAgent).filter(AIAgent.is_active == True).all()
    return templates.TemplateResponse(request=request, name="products.html", context={"user": user, "agents": agents})

@router.get("/portfolio", response_class=HTMLResponse)
def portfolio_page(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    projects = db.query(PortfolioProject).order_by(PortfolioProject.id.desc()).all()
    return templates.TemplateResponse(request=request, name="portfolio.html", context={"user": user, "portfolio": projects})

@router.get("/training", response_class=HTMLResponse)
def training_page(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    batches = db.query(InternBatch).filter(InternBatch.is_active == True).all()
    return templates.TemplateResponse(request=request, name="training.html", context={"user": user, "batches": batches})

@router.get("/contact", response_class=HTMLResponse)
def contact_page(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    services = db.query(Service).filter(Service.is_active == True).all()
    industries = db.query(Industry).filter(Industry.is_active == True).all()
    return templates.TemplateResponse(
        request=request,
        name="contact.html",
        context={"user": user, "services": services, "industries": industries}
    )

@router.get("/register", response_class=HTMLResponse)
def register_client_page(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    if user and user.role:
        return RedirectResponse(url="/portal")
    services = db.query(Service).filter(Service.is_active == True).order_by(Service.display_order.asc()).all()
    industries = db.query(Industry).filter(Industry.is_active == True).order_by(Industry.display_order.asc()).all()
    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={"user": user, "services": services, "industries": industries},
    )

@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, user: User = Depends(get_current_user_optional)):
    if user and user.role:
        if is_ceo_account(user):
            return RedirectResponse(url="/ceo")
        if user.role.name in ["super_admin", "admin"]:
            return RedirectResponse(url="/admin")
        elif user.role.name == "manager":
            return RedirectResponse(url="/manager")
        elif user.role.name == "employee":
            return RedirectResponse(url="/employee")
        elif user.role.name == "client":
            return RedirectResponse(url="/client")
        elif user.role.name == "intern":
            return RedirectResponse(url="/intern")
    return templates.TemplateResponse(request=request, name="login.html", context={"user": user})

@router.get("/portal")
def portal_redirect(user: User = Depends(get_current_user_optional)):
    if not user or not user.role:
        return RedirectResponse(url="/login")
    if is_ceo_account(user):
        return RedirectResponse(url="/ceo")
    role = user.role.name
    if role in ["super_admin", "admin"]:
        return RedirectResponse(url="/admin")
    elif role == "manager":
        return RedirectResponse(url="/manager")
    elif role == "employee":
        return RedirectResponse(url="/employee")
    elif role == "intern":
        return RedirectResponse(url="/intern")
    elif role == "client":
        return RedirectResponse(url="/client")
    return RedirectResponse(url="/")

# 0. Dedicated Executive CEO Portal
@router.get("/ceo", response_class=HTMLResponse)
def ceo_portal(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    is_authenticated_ceo = is_ceo_account(user)

    enquiries = db.query(Enquiry).order_by(Enquiry.created_at.desc()).all()
    clients = db.query(Client).all()
    projects = db.query(Project).order_by(Project.id.desc()).all()
    all_tasks = db.query(Task).order_by(Task.id.desc()).all()
    all_users = db.query(User).all()
    invoices = db.query(Invoice).all()
    audit_logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(20).all()

    total_pipeline_val = sum(inv.amount for inv in invoices if inv.amount)
    for p in projects:
        try:
            val_clean = float("".join(c for c in p.budget if c.isdigit() or c == "."))
            total_pipeline_val += val_clean
        except (ValueError, TypeError):
            total_pipeline_val += 25000.0

    return templates.TemplateResponse(
        request=request,
        name="ceo_portal.html",
        context={
            "user": user,
            "is_authenticated_ceo": is_authenticated_ceo,
            "enquiries": enquiries,
            "clients": clients,
            "projects": projects,
            "all_tasks": all_tasks,
            "all_users": all_users,
            "invoices": invoices,
            "total_pipeline_val": total_pipeline_val,
            "audit_logs": audit_logs
        }
    )

# 1. Admin & BD Portal
@router.get("/admin", response_class=HTMLResponse)
def admin_portal(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    if not user or not user.role or user.role.name not in ["super_admin", "admin"]:
        return RedirectResponse(url="/login?msg=Please+log+in+as+Admin")
    
    enquiries = db.query(Enquiry).order_by(Enquiry.created_at.desc()).all()
    clients = db.query(Client).order_by(Client.id.desc()).all()
    projects = db.query(Project).order_by(Project.id.desc()).all()
    managers = db.query(User).join(User.role).filter(User.role.has(name="manager")).all()
    developers = db.query(User).join(User.role).filter(User.role.has(name="employee")).all()
    interns = db.query(User).join(User.role).filter(User.role.has(name="intern")).all()
    all_tasks = db.query(Task).order_by(Task.id.desc()).all()
    team_messages = db.query(ProjectMessage).filter(ProjectMessage.channel == "team_admin").order_by(ProjectMessage.created_at.desc()).limit(40).all()
    client_messages = db.query(ProjectMessage).filter(ProjectMessage.channel == "admin_client").order_by(ProjectMessage.created_at.desc()).limit(40).all()
    invoices = db.query(Invoice).order_by(Invoice.created_at.desc()).limit(15).all()
    agents = db.query(AIAgent).all()
    knowledge_bases = db.query(KnowledgeBase).all()
    audit_logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(15).all()
    all_users = db.query(User).order_by(User.id.desc()).all()
    roles = db.query(Role).all()
    technologies = (
        db.query(Technology)
        .filter(Technology.is_active == True)
        .order_by(Technology.category.asc(), Technology.subcategory.asc(), Technology.name.asc())
        .all()
    )
    tech_domains = (
        db.query(TechnologyDomain)
        .filter(TechnologyDomain.is_active == True)
        .order_by(TechnologyDomain.domain.asc(), TechnologyDomain.subdomain.asc())
        .all()
    )
    intern_roles = db.query(InternRoleTrack).filter(InternRoleTrack.is_active == True).order_by(InternRoleTrack.id.asc()).all()

    preferred_domain_order = [
        "Artificial Intelligence (AI)",
        "Python Ecosystem",
        "Web & Backend Frameworks",
        "Programming Languages",
        "Frontend & Mobile Frameworks",
        "Databases & Vector Stores",
        "Cloud, DevOps & MLOps",
        "Cyber Security",
    ]
    raw_tree = {}
    for td in tech_domains:
        d_key = (td.domain or "General").strip()
        s_key = (td.subdomain or "General").strip()
        raw_tree.setdefault(d_key, {}).setdefault(s_key, [])
    for t in technologies:
        d_key = (t.category or "General").strip()
        s_key = (t.subcategory or "General").strip()
        raw_tree.setdefault(d_key, {}).setdefault(s_key, []).append(t)

    ordered_domains = [d for d in preferred_domain_order if d in raw_tree] + sorted(
        d for d in raw_tree.keys() if d not in preferred_domain_order
    )
    domain_tree = {d: dict(sorted(raw_tree[d].items(), key=lambda kv: kv[0])) for d in ordered_domains}
    domain_map_json = json.dumps({d: list(subs.keys()) for d, subs in domain_tree.items()})

    return templates.TemplateResponse(
        request=request,
        name="admin_portal.html",
        context={
            "user": user,
            "enquiries": enquiries,
            "clients": clients,
            "projects": projects,
            "managers": managers,
            "developers": developers,
            "interns": interns,
            "all_tasks": all_tasks,
            "team_messages": team_messages,
            "client_messages": client_messages,
            "invoices": invoices,
            "agents": agents,
            "knowledge_bases": knowledge_bases,
            "audit_logs": audit_logs,
            "all_users": all_users,
            "roles": roles,
            "technologies": technologies,
            "tech_domains": tech_domains,
            "domain_tree": domain_tree,
            "domain_map_json": domain_map_json,
            "intern_roles": intern_roles
        }
    )

# 2. Manager Portal (GET)
@router.get("/manager", response_class=HTMLResponse)
def manager_portal(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    if not user or not user.role or user.role.name not in ["super_admin", "admin", "manager"]:
        return RedirectResponse(url="/login?msg=Please+log+in+as+Manager")
    
    if user.role.name in ["super_admin", "admin"]:
        my_clients = db.query(Client).all()
        projects = db.query(Project).all()
    else:
        my_clients = db.query(Client).filter(Client.manager_id == user.id).all()
        projects = db.query(Project).filter((Project.manager_id == user.id) | (Project.client.has(manager_id=user.id))).all()

    tasks_waiting_review = db.query(Task).filter(Task.status == "Under Review").all()
    all_tasks = db.query(Task).order_by(Task.due_date.asc()).all()
    
    employees = db.query(User).join(User.role).filter(User.role.has(name="employee")).all()
    interns = db.query(User).join(User.role).filter(User.role.has(name="intern")).all()
    notifications = db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(10).all()

    return templates.TemplateResponse(
        request=request,
        name="manager_portal.html",
        context={
            "user": user,
            "clients": my_clients,
            "projects": projects,  # <--- Passes project list to Jinja2 dropdown loop
            "tasks_waiting_review": tasks_waiting_review,
            "all_tasks": all_tasks,
            "employees": employees,
            "interns": interns,
            "notifications": notifications
        }
    )

# 2.1 NEW: Manager Portal Form Submission (POST) - Permanently saves website inputs into SQLite DB[cite: 3, 7]
@router.post("/manager/projects/add", response_class=HTMLResponse)
def add_project_from_website(
    request: Request,
    title: str = Form(...),
    description: str = Form(...),
    client_id: Optional[int] = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user_optional)
):
    if not user or not user.role or user.role.name not in ["super_admin", "admin", "manager"]:
        return RedirectResponse(url="/login?msg=Unauthorized", status_code=status.HTTP_303_SEE_OTHER)

    target_client = None
    if client_id:
        target_client = db.query(Client).filter(Client.id == client_id).first()
    if not target_client and user.role.name == "manager":
        target_client = db.query(Client).filter(Client.manager_id == user.id).first()
    if not target_client:
        target_client = db.query(Client).first()
    if not target_client:
        target_client = Client(
            name="Internal Initiatives",
            code="CAC-INTERNAL",
            industry="Technology",
            manager_id=user.id if user.role.name == "manager" else None,
        )
        db.add(target_client)
        db.commit()
        db.refresh(target_client)

    new_project = Project(
        client_id=target_client.id,
        manager_id=user.id if user.role.name == "manager" else target_client.manager_id,
        title=title,
        description=description,
        status="in_progress"
    )

    db.add(new_project)
    db.commit()
    db.refresh(new_project)

    return RedirectResponse(url="/manager?success=ProjectCreated", status_code=status.HTTP_303_SEE_OTHER)

# 3. Employee / Developer Portal
@router.get("/employee", response_class=HTMLResponse)
def employee_portal(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    if not user or not user.role or user.role.name not in ["super_admin", "admin", "manager", "employee"]:
        return RedirectResponse(url="/login?msg=Please+log+in+as+Developer")
    
    my_tasks = db.query(Task).filter(Task.assigned_to_id == user.id).all()
    all_projects = db.query(Project).order_by(Project.id.desc()).all()
    assigned_proj_ids = {t.project_id for t in my_tasks}
    for p in all_projects:
        try:
            for member in json.loads(p.assigned_team_json or "[]"):
                if member.get("id") == user.id:
                    assigned_proj_ids.add(p.id)
        except Exception:
            pass
    my_projects = [p for p in all_projects if p.id in assigned_proj_ids] or all_projects
    proj_ids = [p.id for p in my_projects]
    team_messages = (
        db.query(ProjectMessage)
        .filter(ProjectMessage.channel == "team_admin", ProjectMessage.project_id.in_(proj_ids))
        .order_by(ProjectMessage.created_at.asc())
        .all()
        if proj_ids else []
    )
    interns = db.query(User).join(User.role).filter(User.role.has(name="intern")).all()
    notifications = db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(10).all()

    return templates.TemplateResponse(
        request=request,
        name="employee_portal.html",
        context={
            "user": user,
            "my_tasks": my_tasks,
            "projects": my_projects,
            "team_messages": team_messages,
            "interns": interns,
            "notifications": notifications
        }
    )

# 4. Client Portal
@router.get("/client", response_class=HTMLResponse)
def client_portal(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    if not user or not user.role or user.role.name not in ["client", "super_admin", "admin"]:
        return RedirectResponse(url="/login?msg=Please+log+in+with+client+credentials")
    
    tenant_id = user.tenant_id
    if not tenant_id and user.role.name in ["super_admin", "admin"]:
        first_client = db.query(Client).first()
        tenant_id = first_client.id if first_client else None
        
    client = db.query(Client).filter(Client.id == tenant_id).first() if tenant_id else None
    projects = db.query(Project).filter(Project.client_id == tenant_id).order_by(Project.id.desc()).all() if tenant_id else []
    proj_ids = [p.id for p in projects]
    client_messages = (
        db.query(ProjectMessage)
        .filter(ProjectMessage.channel == "admin_client", ProjectMessage.project_id.in_(proj_ids))
        .order_by(ProjectMessage.created_at.asc())
        .all()
        if proj_ids else []
    )
    invoices = db.query(Invoice).filter(Invoice.client_id == tenant_id).all() if tenant_id else []
    tickets = db.query(SupportTicket).filter(SupportTicket.client_id == tenant_id).order_by(SupportTicket.created_at.desc()).all() if tenant_id else []
    kb = db.query(KnowledgeBase).filter((KnowledgeBase.tenant_id == tenant_id) | (KnowledgeBase.tenant_id == None)).all()

    return templates.TemplateResponse(
        request=request,
        name="client_portal.html",
        context={
            "user": user,
            "client": client,
            "projects": projects,
            "client_messages": client_messages,
            "invoices": invoices,
            "tickets": tickets,
            "knowledge_bases": kb
        }
    )

# 5. Intern Portal
@router.get("/intern", response_class=HTMLResponse)
def intern_portal(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user_optional)):
    if not user or not user.role or user.role.name not in ["intern", "employee", "manager", "super_admin", "admin"]:
        return RedirectResponse(url="/login?msg=Please+log+in+with+intern+account")
    
    my_tasks = db.query(Task).filter(Task.assigned_to_id == user.id).all()
    all_projects = db.query(Project).order_by(Project.id.desc()).all()
    assigned_proj_ids = {t.project_id for t in my_tasks}
    for p in all_projects:
        try:
            for member in json.loads(p.assigned_team_json or "[]"):
                if member.get("id") == user.id:
                    assigned_proj_ids.add(p.id)
        except Exception:
            pass
    my_projects = [p for p in all_projects if p.id in assigned_proj_ids] or all_projects
    proj_ids = [p.id for p in my_projects]
    team_messages = (
        db.query(ProjectMessage)
        .filter(ProjectMessage.channel == "team_admin", ProjectMessage.project_id.in_(proj_ids))
        .order_by(ProjectMessage.created_at.asc())
        .all()
        if proj_ids else []
    )
    batches = db.query(InternBatch).all()
    module_tasks = db.query(InternTask).all()
    submissions = db.query(InternSubmission).filter(InternSubmission.intern_id == user.id).all() if user.role.name == "intern" else db.query(InternSubmission).all()
    notifications = db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(10).all()

    return templates.TemplateResponse(
        request=request,
        name="intern_portal.html",
        context={
            "user": user,
            "my_tasks": my_tasks,
            "my_projects": my_projects,
            "team_messages": team_messages,
            "batches": batches,
            "tasks": module_tasks,
            "submissions": submissions,
            "notifications": notifications
        }
    )