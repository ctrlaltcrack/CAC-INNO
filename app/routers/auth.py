import json
from datetime import timedelta
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.core.config import settings
from app.core.security import verify_password, create_access_token, get_password_hash
from app.core.permissions import get_current_user, require_admin, require_super_admin
from app.models.user import User, Role
from app.models.audit import AuditLog
from app.models.client_project import Client, Project, Milestone, Notification
from app.schemas.user import LoginRequest, TokenResponse, UserOut, UserCreate, ClientSelfRegisterRequest

router = APIRouter(prefix="/auth", tags=["Authentication"])

# In-memory tracking of CEO login attempts on standard employee login portal
ceo_standard_login_attempts: dict = {}

def is_ceo_account(user: User) -> bool:
    """Helper to detect if a user account is the Chief Executive Officer"""
    if not user:
        return False
    email_clean = user.email.strip().lower()
    # Only true CEO email or executive title qualifies as CEO
    if email_clean == "ceo@cac-innovations.com":
        return True
    if user.title and ("ceo" in user.title.lower() or "chief executive" in user.title.lower()):
        return True
    return False

def require_ceo(current_user: User = Depends(get_current_user)) -> User:
    """Strict Dependency: Restricts access exclusively to CEO. Admin is denied."""
    if not is_ceo_account(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: Private CEO Executive authorization required."
        )
    return current_user

@router.post("/token", response_model=dict)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == form_data.username.strip().lower()).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="User account is inactive")

    access_token = create_access_token(
        data={"sub": str(user.id), "email": user.email, "role": user.role.name if user.role else "client"}
    )
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/login", response_model=TokenResponse)
def login_json(
    credentials: LoginRequest,
    response: Response,
    request: Request,
    db: Session = Depends(get_db)
):
    email_clean = credentials.email.strip().lower()
    user = db.query(User).filter(User.email == email_clean).first()
    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Account is deactivated")

    client_ip = request.client.host if request.client else "standard"
    user_is_ceo = is_ceo_account(user)

    # 1. SPECIAL CEO SECURITY POLICY
    # Block CEO credentials on standard /login portal with alerts
    if user_is_ceo and not credentials.is_ceo_portal:
        current_attempts = ceo_standard_login_attempts.get(client_ip, 0) + 1
        ceo_standard_login_attempts[client_ip] = current_attempts

        if current_attempts == 1:
            audit = AuditLog(
                user_id=user.id,
                user_email=user.email,
                action="CEO_LOGIN_WARNING",
                ip_address=client_ip,
                details="CEO credentials entered on standard portal (/login). Warning issued."
            )
            db.add(audit)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="WARNING: CEO credentials detected on standard employee login portal. Executive Leadership must log in via /ceo."
            )
        else:
            audit = AuditLog(
                user_id=user.id,
                user_email=user.email,
                action="CEO_SECURITY_ALERT_LOCKED",
                ip_address=client_ip,
                details="SECURITY ALERT: Repeated attempt using CEO credentials on standard portal. Portal locked."
            )
            db.add(audit)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="SECURITY ALERT: Executive credentials entered on standard portal twice. Redirecting to /ceo."
            )

    # 2. RESTRICT CEO PORTAL (/ceo) TO EXECUTIVES ONLY
    if credentials.is_ceo_portal and not user_is_ceo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: The Executive CEO Portal is restricted to Chief Executive Officers only."
        )

    if user_is_ceo and credentials.is_ceo_portal:
        ceo_standard_login_attempts.pop(client_ip, None)

    # 3. ROLE TYPE VALIDATION
    if credentials.login_type and not credentials.is_ceo_portal:
        user_role_name = user.role.name if user.role else "client"
        allowed = False
        if credentials.login_type == "admin" and user_role_name in ["admin", "super_admin"]:
            allowed = True
        elif credentials.login_type == user_role_name:
            allowed = True

        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Role Type Mismatch: Please select your assigned role type."
            )

    access_token = create_access_token(
        data={"sub": str(user.id), "email": user.email, "role": user.role.name if user.role else "client"}
    )

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
        samesite="lax",
        secure=request.url.scheme == "https"
    )

    # Private Audit Log: Records user authentication invisibly for CEO view
    audit_action = "CEO_EXECUTIVE_LOGIN" if (user_is_ceo and credentials.is_ceo_portal) else "USER_LOGIN"
    audit = AuditLog(
        user_id=user.id,
        user_email=user.email,
        action=audit_action,
        ip_address=client_ip,
        details=f"User {user.email} authenticated as {user.role.name if user.role else 'user'} via {'CEO Portal (/ceo)' if credentials.is_ceo_portal else 'Standard Portal (/login)'}"
    )
    db.add(audit)
    db.commit()

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=user
    )

# -------------------------------------------------------------------------
# PRIVATE CEO AUDIT LOG STREAM (EXCLUSIVELY FOR CEO - HIDDEN FROM ADMINS)
# -------------------------------------------------------------------------
@router.get("/ceo/audit-logs")
def get_private_ceo_audit_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_ceo)
):
    """
    Private Endpoint: Allows ONLY the CEO to view system user activity and login logs.
    Admins calling this endpoint receive a 403 Forbidden error.
    """
    logs = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(200).all()
    return logs

@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(key="access_token", path="/")
    return {"message": "Logged out successfully"}

@router.get("/me", response_model=UserOut)
def read_current_user(current_user: User = Depends(get_current_user)):
    return current_user

@router.get("/users", response_model=List[UserOut])
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Admin endpoint: List all registered employees, managers, interns, and clients"""
    return db.query(User).order_by(User.id.desc()).all()

@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_employee_credentials(
    user_in: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    email = user_in.email.strip().lower()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"An account with email '{email}' already exists."
        )

    role = db.query(Role).filter(Role.name == user_in.role_name).first()
    if not role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Role '{user_in.role_name}' does not exist."
        )

    if user_in.role_name == "super_admin" and current_user.role.name != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a Super Admin can create another Super Admin account."
        )

    skills_json_str = "[]"
    if user_in.skills:
        skills_json_str = json.dumps(user_in.skills)
    elif user_in.skills_json:
        skills_json_str = user_in.skills_json

    new_user = User(
        email=email,
        hashed_password=get_password_hash(user_in.password),
        full_name=user_in.full_name.strip(),
        title=user_in.title,
        department=user_in.department,
        skills_json=skills_json_str,
        role_id=role.id,
        tenant_id=user_in.tenant_id,
        is_active=user_in.is_active
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    audit = AuditLog(
        user_id=current_user.id,
        user_email=current_user.email,
        action="USER_CREATED",
        ip_address=request.client.host if request.client else None,
        details=f"Admin {current_user.email} created credentials for {new_user.email} with role '{role.name}'"
    )
    db.add(audit)
    db.commit()

    return new_user

@router.delete("/users/{user_id}")
def delete_employee_account(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    if current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own active administrator account."
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if user.email in ("admin@cac-innovations.com", "ceo@cac-innovations.com"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete root system Super Admin or Executive CEO.")

    target_email = user.email
    db.delete(user)
    db.commit()

    audit = AuditLog(
        user_id=current_user.id,
        user_email=current_user.email,
        action="USER_DELETED",
        ip_address=request.client.host if request.client else None,
        details=f"Admin {current_user.email} removed user account {target_email}"
    )
    db.add(audit)
    db.commit()

    return {"message": f"User account {target_email} deleted successfully."}


@router.post("/register-client", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_client_self_service(
    reg_in: ClientSelfRegisterRequest,
    response: Response,
    request: Request,
    db: Session = Depends(get_db)
):
    """Public Client Self-Registration endpoint (via shared /register link).
    Developers and Interns cannot self-register — only Clients can.
    """
    import re
    email_clean = reg_in.email.strip().lower()
    if db.query(User).filter(User.email == email_clean).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"An account with email '{email_clean}' is already registered. Please sign in at /login."
        )

    client_role = db.query(Role).filter(Role.name == "client").first()
    if not client_role:
        raise HTTPException(status_code=500, detail="Client role is not initialized")

    company_clean = reg_in.company_name.strip() or f"{reg_in.full_name.strip()} Org"
    code_prefix = re.sub(r"[^A-Z0-9]", "", company_clean.upper())[:10] or "CLIENT"
    code = f"{code_prefix}-{db.query(Client).count() + 1}"
    while db.query(Client).filter(Client.code == code).first():
        code = f"{code_prefix}-{db.query(Client).count() + 2}"

    client = Client(
        name=company_clean,
        code=code,
        industry=(reg_in.industry or "Technology").strip(),
        primary_contact_name=reg_in.full_name.strip(),
        primary_contact_email=email_clean,
        tier="Registered Client",
        is_active=True,
    )
    db.add(client)
    db.commit()
    db.refresh(client)

    client_user = User(
        email=email_clean,
        hashed_password=get_password_hash(reg_in.password),
        full_name=reg_in.full_name.strip(),
        title="Client Stakeholder",
        department=company_clean,
        role_id=client_role.id,
        tenant_id=client.id,
        is_active=True,
    )
    db.add(client_user)
    db.commit()
    db.refresh(client_user)

    project = Project(
        client_id=client.id,
        title=reg_in.project_title.strip(),
        description=reg_in.project_description.strip(),
        status="pending_admin_assignment",
        is_finalized=False,
        submitted_to_ceo=False,
        payment_status="unpaid",
        github_link_released=False,
        progress_percentage=0,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    db.add(Milestone(
        project_id=project.id,
        title="Phase 1: Scope Confirmation, Team Assignment & CEO Approval",
        deliverables="Admin assigns Developer & Intern team + project cost, followed by CEO project sign-off.",
        status="in_progress",
    ))

    # Notify Admins of new self-registered client & project
    admins = db.query(User).join(User.role).filter(User.role.has(Role.name.in_(["super_admin", "admin"]))).all()
    for adm in admins:
        if not is_ceo_account(adm):
            db.add(Notification(
                user_id=adm.id,
                title="New Client Self-Registered",
                message=f"{client.name} ({client_user.full_name}) registered project '{project.title}'. Assign Developer/Intern & submit to CEO.",
                link="/admin#workflowProjects",
                notification_type="lead_created",
            ))

    db.add(AuditLog(
        user_id=client_user.id,
        user_email=client_user.email,
        action="CLIENT_SELF_REGISTERED",
        entity="project",
        entity_id=str(project.id),
        ip_address=request.client.host if request.client else None,
        details=f"Client '{client.name}' ({client_user.email}) self-registered with project '{project.title}'",
    ))
    db.commit()

    access_token = create_access_token(
        data={"sub": str(client_user.id), "email": client_user.email, "role": "client"}
    )
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
        samesite="lax",
        secure=request.url.scheme == "https",
    )
    return TokenResponse(access_token=access_token, token_type="bearer", user=client_user)
