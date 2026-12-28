import json
import os
import re
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.core.permissions import get_current_user, require_admin, require_manager, require_employee
from app.routers.auth import require_ceo, is_ceo_account
from app.models.client_project import (
    Project, Milestone, Task, SupportTicket, Client, Notification, Invoice, ProjectMessage
)
from app.models.user import User, Role
from app.models.audit import AuditLog
from app.schemas.client_project import (
    ProjectCreate, ProjectOut, MilestoneCreate, MilestoneOut,
    TaskCreate, TaskOut, TaskSubmit, TaskReview,
    ConvertLeadRequest, SupportTicketCreate, SupportTicketOut,
    NotificationOut, InvoiceOut, DirectProjectCreate,
    ClientOut, AssignClientManagerRequest,
    ClientNewProjectRequest, SubmitProjectToCeoRequest, CeoProjectDecisionRequest,
    ProjectMessageCreate, ProjectMessageOut,
    AdminClientUpdateRequest, ClientAcceptWorkRequest,
    AdminRequestPaymentRequest, AdminVerifyPaymentRequest,
)
from app.services.project_service import ProjectWorkflowService

router = APIRouter(prefix="/projects", tags=["Projects & Tasks Operations"])

PAYMENTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "storage", "payments"
)
ALLOWED_SCREENSHOT_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def _serialize_project_for_user(project: Project, user: User) -> ProjectOut:
    """Withhold GitHub links from Clients until payment screenshot is approved by Admin."""
    out = ProjectOut.model_validate(project)
    if user and user.role and user.role.name == "client":
        unlocked = bool(project.payment_status == "approved" and project.github_link_released)
        if not unlocked:
            out.repo_url = None
            for t in out.tasks:
                t.pr_url = None
                t.repo_url = None
    return out


@router.get("/", response_model=List[ProjectOut])
def list_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role.name == "client":
        if not current_user.tenant_id:
            return []
        projs = db.query(Project).filter(Project.client_id == current_user.tenant_id).all()
        return [_serialize_project_for_user(p, current_user) for p in projs]
    elif current_user.role.name == "manager":
        projs = db.query(Project).filter((Project.manager_id == current_user.id) | (Project.manager_id == None)).all()
        return [_serialize_project_for_user(p, current_user) for p in projs]
    projs = db.query(Project).all()
    return [_serialize_project_for_user(p, current_user) for p in projs]


@router.post("/", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    proj_in: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager)
):
    project = Project(**proj_in.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.post("/client-request", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_client_project_request(
    req: ClientNewProjectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Client endpoint: Submit a new project request from /client."""
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="No client organization linked to this account.")

    project = Project(
        client_id=current_user.tenant_id,
        title=req.title.strip(),
        description=req.description.strip(),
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
        title="Phase 1: Team Assignment & CEO Project Approval",
        deliverables="Admin assigns Developer/Intern team and submits project to CEO for sign-off.",
        status="in_progress",
    ))

    admins = db.query(User).join(User.role).filter(User.role.has(Role.name.in_(["super_admin", "admin"]))).all()
    for adm in admins:
        if not is_ceo_account(adm):
            ProjectWorkflowService.create_notification(
                db, adm.id, "New Client Project Submitted",
                f"{current_user.full_name} submitted project '{project.title}'. Assign Developer/Intern & forward to CEO.",
                "/admin", "lead_created",
            )
    db.commit()
    db.refresh(project)
    return _serialize_project_for_user(project, current_user)


# -------------------------------------------------------------------------
# ADMIN -> CEO PROJECT SUBMISSION & CEO PROJECT / TASK APPROVALS
# -------------------------------------------------------------------------
@router.post("/{project_id}/submit-to-ceo", response_model=ProjectOut)
def submit_project_to_ceo_endpoint(
    project_id: int,
    req: SubmitProjectToCeoRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Admin assigns Developers & Interns + Project Cost and forwards details to CEO for approval."""
    try:
        project = ProjectWorkflowService.submit_project_to_ceo(db, project_id, req, current_user)
        return project
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{project_id}/finalize")
def finalize_project_by_ceo(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_ceo)
):
    """Exclusive CEO Endpoint: Marks a project as approved/finalized (is_finalized = True)."""
    try:
        project = ProjectWorkflowService.ceo_decide_project(db, project_id, True, "Approved by CEO", current_user)
        return {"success": True, "message": f"Project '{project.title}' successfully approved by CEO!"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{project_id}/ceo-decision", response_model=ProjectOut)
def ceo_project_decision_endpoint(
    project_id: int,
    req: CeoProjectDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_ceo),
):
    """CEO approves or requests revisions on a project submitted by Admin."""
    try:
        return ProjectWorkflowService.ceo_decide_project(db, project_id, req.approved, req.notes, current_user)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/tasks/{task_id}/ceo-approve", response_model=TaskOut)
def ceo_approve_task_endpoint(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_ceo),
):
    """Exclusive CEO Endpoint: Approves a task assigned by Admin."""
    try:
        return ProjectWorkflowService.ceo_approve_task(db, task_id, current_user)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/clients/{client_id}/assign-manager", response_model=ClientOut)
def assign_client_manager_endpoint(
    client_id: int,
    req: AssignClientManagerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Admin endpoint: Assign a Client to a designated Account Manager"""
    try:
        client = ProjectWorkflowService.assign_client_manager(db, client_id, req.manager_id, current_user)
        return ClientOut(
            id=client.id,
            name=client.name,
            code=client.code,
            industry=client.industry,
            primary_contact_name=client.primary_contact_name,
            primary_contact_email=client.primary_contact_email,
            tier=client.tier,
            manager_id=client.manager_id,
            manager_name=client.manager.full_name if client.manager else None,
            is_active=client.is_active,
            created_at=client.created_at
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/convert-lead", response_model=ProjectOut)
def convert_lead_to_project(
    req: ConvertLeadRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    try:
        project = ProjectWorkflowService.convert_lead_to_client_and_project(db, req, current_user)
        return project
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/direct", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project_direct(
    req: DirectProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Admin endpoint: Directly create a new project workspace with client & tech stack"""
    client_name = req.client_name.strip()
    client = db.query(Client).filter(Client.name.ilike(client_name)).first()
    if not client:
        clean_code = re.sub(r'[^A-Z0-9]', '', client_name.upper())[:10] or "CLIENT"
        code = f"{clean_code}-{db.query(Client).count() + 1}"
        client = Client(
            name=client_name,
            code=code,
            industry="Technology",
            tier="Standard",
            manager_id=req.manager_id
        )
        db.add(client)
        db.commit()
        db.refresh(client)
    elif req.manager_id and not client.manager_id:
        client.manager_id = req.manager_id
        db.commit()

    project = Project(
        client_id=client.id,
        manager_id=req.manager_id,
        title=req.title.strip(),
        description=req.description.strip() if req.description else None,
        budget=req.budget,
        tech_stack_json=json.dumps(req.tech_stack) if req.tech_stack else '["FastAPI", "Python"]',
        target_delivery_date=req.target_delivery_date,
        repo_url=req.repo_url,
        status="in_progress",
        progress_percentage=0,
        is_finalized=False
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    m1 = Milestone(
        project_id=project.id,
        title="Phase 1: Architecture, Data Schema & Setup",
        deliverables="Architecture specification & repository setup",
        status="in_progress"
    )
    db.add(m1)
    db.commit()
    db.refresh(project)

    return project


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if current_user.role.name == "client" and current_user.tenant_id != project.client_id:
        raise HTTPException(status_code=403, detail="Unauthorized access to this project")
    return _serialize_project_for_user(project, current_user)


# -------------------------------------------------------------------------
# MEDIATED RELAY MESSAGING HUB (Dev/Intern <-> Admin <-> Client)
# -------------------------------------------------------------------------
@router.get("/{project_id}/messages", response_model=List[ProjectMessageOut])
def list_project_messages(
    project_id: int,
    channel: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    role_name = current_user.role.name if current_user.role else "client"
    query = db.query(ProjectMessage).filter(ProjectMessage.project_id == project_id)

    if role_name == "client":
        if current_user.tenant_id != project.client_id:
            raise HTTPException(status_code=403, detail="Forbidden")
        query = query.filter(ProjectMessage.channel == "admin_client")
    elif role_name in ("employee", "intern"):
        query = query.filter(ProjectMessage.channel == "team_admin")
    else:
        if channel in ("team_admin", "admin_client"):
            query = query.filter(ProjectMessage.channel == channel)

    msgs = query.order_by(ProjectMessage.created_at.asc(), ProjectMessage.id.asc()).all()
    results = []
    for m in msgs:
        item = ProjectMessageOut.model_validate(m)
        item.sender_name = m.sender.full_name if m.sender else m.sender_role.title()
        results.append(item)
    return results


@router.post("/{project_id}/messages", response_model=ProjectMessageOut, status_code=status.HTTP_201_CREATED)
def post_project_message(
    project_id: int,
    msg_in: ProjectMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Mediated communication endpoint:
    - Developers & Interns can only message Admin (channel='team_admin').
    - Clients can only message Admin (channel='admin_client').
    - Admin can message either channel, reply directly, or relay questions/answers between them.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    role_name = current_user.role.name if current_user.role else "client"
    channel = msg_in.channel

    if role_name in ("employee", "intern"):
        if channel != "team_admin":
            raise HTTPException(status_code=403, detail="Developers and Interns must request details through Admin.")
    elif role_name == "client":
        if current_user.tenant_id != project.client_id:
            raise HTTPException(status_code=403, detail="Unauthorized project access")
        if channel != "admin_client":
            raise HTTPException(status_code=403, detail="Clients communicate exclusively through Admin.")
    elif role_name not in ("super_admin", "admin", "manager"):
        raise HTTPException(status_code=403, detail="Unauthorized role")

    if channel not in ("team_admin", "admin_client"):
        raise HTTPException(status_code=400, detail="Invalid channel. Must be 'team_admin' or 'admin_client'.")

    sender_label = "ceo" if is_ceo_account(current_user) else role_name
    msg = ProjectMessage(
        project_id=project_id,
        channel=channel,
        sender_id=current_user.id,
        sender_role=sender_label,
        recipient_id=msg_in.recipient_id,
        message_type=msg_in.message_type or "question",
        content=msg_in.content.strip(),
        relayed_from_id=msg_in.relayed_from_id,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    # Dispatch notifications to appropriate recipients
    if role_name in ("employee", "intern", "client"):
        admins = db.query(User).join(User.role).filter(User.role.has(Role.name.in_(["super_admin", "admin"]))).all()
        for adm in admins:
            if not is_ceo_account(adm):
                ProjectWorkflowService.create_notification(
                    db, adm.id,
                    f"New {role_name.title()} Message on '{project.title}'",
                    f"{current_user.full_name}: {msg.content[:120]}",
                    "/admin", "project_message",
                )
    elif channel == "admin_client":
        client_users = db.query(User).filter(User.tenant_id == project.client_id).all()
        for cu in client_users:
            ProjectWorkflowService.create_notification(
                db, cu.id,
                f"Admin Update on '{project.title}'",
                msg.content[:120],
                "/client", "project_message",
            )
    elif channel == "team_admin":
        target_ids = set()
        if msg_in.recipient_id:
            target_ids.add(msg_in.recipient_id)
        else:
            try:
                for member in json.loads(project.assigned_team_json or "[]"):
                    if member.get("id"):
                        target_ids.add(member["id"])
            except Exception:
                pass
            for t in project.tasks:
                if t.assigned_to_id:
                    target_ids.add(t.assigned_to_id)
        for uid in target_ids:
            ProjectWorkflowService.create_notification(
                db, uid,
                f"Admin Clarification on '{project.title}'",
                msg.content[:120],
                "/portal", "project_message",
            )

    out = ProjectMessageOut.model_validate(msg)
    out.sender_name = current_user.full_name
    return out


# -------------------------------------------------------------------------
# COMPLETION UPDATE, CLIENT ACCEPTANCE, PAYMENT SCREENSHOT & GITHUB RELEASE
# -------------------------------------------------------------------------
@router.post("/{project_id}/admin-client-update", response_model=ProjectOut)
def admin_send_completion_update_to_client(
    project_id: int,
    req: AdminClientUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Admin verifies developer's GitHub submission, sets Project Cost (INR), and updates Client (GitHub URL remains locked)."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    project.budget = req.project_cost.strip()
    project.client_update_summary = req.update_summary.strip()
    if req.deliverable_github_url:
        project.repo_url = req.deliverable_github_url.strip()
    if project.status != "completed":
        project.status = "awaiting_client_acceptance"
    db.commit()
    db.refresh(project)

    db.add(ProjectMessage(
        project_id=project.id,
        channel="admin_client",
        sender_id=current_user.id,
        sender_role="admin",
        message_type="client_update",
        content=f"Project Update (Project Cost: {project.budget}): {project.client_update_summary}",
    ))
    db.commit()

    client_users = db.query(User).filter(User.tenant_id == project.client_id).all()
    for cu in client_users:
        ProjectWorkflowService.create_notification(
            db, cu.id,
            f"Project Ready for Your Review: '{project.title}'",
            f"Admin posted a completion update (Cost: {project.budget}). Review and accept in your Client Portal.",
            "/client", "client_update",
        )
    return project


@router.post("/{project_id}/client-accept", response_model=ProjectOut)
def client_accept_project_work(
    project_id: int,
    req: ClientAcceptWorkRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Client accepts the completed work update and notifies Admin."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if current_user.role.name == "client" and current_user.tenant_id != project.client_id:
        raise HTTPException(status_code=403, detail="Unauthorized access")

    note = (req.acceptance_note or "Client accepted the project deliverables.").strip()
    project.client_accepted = True
    project.client_acceptance_note = note
    db.commit()
    db.refresh(project)

    db.add(ProjectMessage(
        project_id=project.id,
        channel="admin_client",
        sender_id=current_user.id,
        sender_role="client",
        message_type="client_acceptance",
        content=f"Client Accepted Work: {note}",
    ))
    db.commit()

    admins = db.query(User).join(User.role).filter(User.role.has(Role.name.in_(["super_admin", "admin"]))).all()
    for adm in admins:
        if not is_ceo_account(adm):
            ProjectWorkflowService.create_notification(
                db, adm.id,
                f"Client Accepted '{project.title}'",
                f"{current_user.full_name} accepted the update. Confirm and request payment completion.",
                "/admin", "client_acceptance",
            )
    return _serialize_project_for_user(project, current_user)


@router.post("/{project_id}/request-payment", response_model=ProjectOut)
def admin_request_payment_completion(
    project_id: int,
    req: AdminRequestPaymentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Admin confirms Client acceptance and requests payment completion + payment screenshot upload."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if req.project_cost:
        project.budget = req.project_cost.strip()
    project.payment_status = "payment_requested"
    instructions = (
        req.payment_instructions
        or f"Please complete the payment of {project.budget or 'agreed project cost'} and upload your payment screenshot in the Client Portal to unlock your GitHub deliverable link."
    ).strip()
    project.payment_admin_note = instructions
    db.commit()
    db.refresh(project)

    db.add(ProjectMessage(
        project_id=project.id,
        channel="admin_client",
        sender_id=current_user.id,
        sender_role="admin",
        message_type="payment_request",
        content=f"Payment Confirmation Requested ({project.budget or 'Project Cost'}): {instructions}",
    ))
    db.commit()

    client_users = db.query(User).filter(User.tenant_id == project.client_id).all()
    for cu in client_users:
        ProjectWorkflowService.create_notification(
            db, cu.id,
            f"Complete Payment for '{project.title}'",
            instructions,
            "/client", "payment_request",
        )
    return project


@router.post("/{project_id}/payment-screenshot", response_model=ProjectOut)
async def upload_payment_screenshot(
    project_id: int,
    screenshot: UploadFile = File(...),
    payment_reference: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Client uploads payment screenshot image on the website for Admin verification."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if current_user.role.name == "client" and current_user.tenant_id != project.client_id:
        raise HTTPException(status_code=403, detail="Unauthorized access")

    ext = os.path.splitext(screenshot.filename or "")[1].lower()
    if ext not in ALLOWED_SCREENSHOT_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Please upload a PNG, JPG, JPEG, WEBP, or GIF screenshot.",
        )

    content = await screenshot.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded screenshot file is empty.")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Screenshot exceeds 10 MB limit.")

    os.makedirs(PAYMENTS_DIR, exist_ok=True)
    stored_filename = f"project_{project_id}_{uuid.uuid4().hex[:12]}{ext}"
    stored_path = os.path.join(PAYMENTS_DIR, stored_filename)
    with open(stored_path, "wb") as f:
        f.write(content)

    # Store internal filename reference via ProjectDocument or encoded path; expose clean API URL
    project.payment_screenshot_url = f"/api/v1/projects/{project.id}/payment-screenshot?file={stored_filename}"
    project.payment_reference = (payment_reference or "").strip() or None
    project.payment_status = "screenshot_uploaded"
    db.commit()
    db.refresh(project)

    db.add(ProjectMessage(
        project_id=project.id,
        channel="admin_client",
        sender_id=current_user.id,
        sender_role="client",
        message_type="payment_screenshot",
        content=f"Payment screenshot uploaded by {current_user.full_name}."
        + (f" Reference: {project.payment_reference}" if project.payment_reference else ""),
    ))
    db.commit()

    admins = db.query(User).join(User.role).filter(User.role.has(Role.name.in_(["super_admin", "admin"]))).all()
    for adm in admins:
        if not is_ceo_account(adm):
            ProjectWorkflowService.create_notification(
                db, adm.id,
                f"Payment Screenshot Uploaded for '{project.title}'",
                f"{current_user.full_name} uploaded payment proof. Approve screenshot to release GitHub link.",
                "/admin", "payment_uploaded",
            )
    return _serialize_project_for_user(project, current_user)


@router.get("/{project_id}/payment-screenshot")
def view_payment_screenshot(
    project_id: int,
    file: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Serve uploaded payment screenshot strictly to Admin, CEO, or the project's Client."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or not project.payment_screenshot_url:
        raise HTTPException(status_code=404, detail="Payment screenshot not found")

    role_name = current_user.role.name if current_user.role else ""
    if role_name == "client" and current_user.tenant_id != project.client_id:
        raise HTTPException(status_code=403, detail="Unauthorized access")
    if role_name not in ("super_admin", "admin", "client"):
        raise HTTPException(status_code=403, detail="Only Admin, CEO, or Client may view payment screenshots")

    # Extract safe basename from stored URL
    stored_url = project.payment_screenshot_url
    expected_file = stored_url.split("file=")[-1] if "file=" in stored_url else os.path.basename(stored_url)
    safe_name = os.path.basename(file or expected_file)
    if safe_name != os.path.basename(expected_file):
        raise HTTPException(status_code=403, detail="Invalid screenshot reference")

    full_path = os.path.join(PAYMENTS_DIR, safe_name)
    if not os.path.isfile(full_path):
        raise HTTPException(status_code=404, detail="Screenshot file missing on server")
    return FileResponse(full_path)


@router.post("/{project_id}/verify-payment", response_model=ProjectOut)
def admin_verify_payment_and_release_github(
    project_id: int,
    req: AdminVerifyPaymentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Admin approves (or rejects) the Client's payment screenshot.
    When approved, automatically unlocks and shares the GitHub link with the Client.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if req.github_url:
        project.repo_url = req.github_url.strip()

    if req.approved:
        # Auto-pick approved task PR URL if project.repo_url wasn't set yet
        if not project.repo_url:
            for t in project.tasks:
                if t.pr_url:
                    project.repo_url = t.pr_url
                    break
        if not project.repo_url:
            raise HTTPException(
                status_code=400,
                detail="Please provide the final GitHub link (or approve a developer task with a GitHub link) before releasing to the Client.",
            )

        project.payment_status = "approved"
        project.github_link_released = True
        project.payment_admin_note = req.admin_note or "Payment verified and approved. GitHub link released."
        project.status = "completed"
        project.progress_percentage = 100
        msg_body = f"Payment Approved! Your deliverable GitHub link is now unlocked: {project.repo_url}"
        action_code = "PAYMENT_APPROVED_GITHUB_RELEASED"
    else:
        project.payment_status = "rejected"
        project.github_link_released = False
        project.payment_admin_note = req.admin_note or "Payment screenshot could not be verified. Please re-upload a clear screenshot."
        msg_body = f"Payment Screenshot Needs Attention: {project.payment_admin_note}"
        action_code = "PAYMENT_SCREENSHOT_REJECTED"

    db.commit()
    db.refresh(project)

    db.add(ProjectMessage(
        project_id=project.id,
        channel="admin_client",
        sender_id=current_user.id,
        sender_role="admin",
        message_type="payment_verified" if req.approved else "payment_rejected",
        content=msg_body,
    ))
    db.add(AuditLog(
        user_id=current_user.id,
        user_email=current_user.email,
        action=action_code,
        entity="project",
        entity_id=str(project.id),
        details=msg_body,
    ))
    db.commit()

    client_users = db.query(User).filter(User.tenant_id == project.client_id).all()
    for cu in client_users:
        ProjectWorkflowService.create_notification(
            db, cu.id,
            "Payment Verified — GitHub Link Released!" if req.approved else "Payment Screenshot Rejected",
            msg_body,
            "/client", "payment_verified",
        )
    return project


# Milestones
@router.post("/{project_id}/milestones", response_model=MilestoneOut)
def add_milestone(
    project_id: int,
    milestone_in: MilestoneCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager)
):
    milestone = Milestone(**milestone_in.model_dump())
    db.add(milestone)
    db.commit()
    db.refresh(milestone)
    return milestone


# Tasks Workflow
@router.post("/tasks", response_model=TaskOut)
def assign_new_task(
    task_in: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_employee)
):
    try:
        return ProjectWorkflowService.assign_task(db, task_in, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/tasks/my", response_model=List[TaskOut])
def get_my_tasks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(Task).filter(Task.assigned_to_id == current_user.id).order_by(Task.due_date.asc()).all()


@router.post("/tasks/{task_id}/submit", response_model=TaskOut)
def submit_task(
    task_id: int,
    sub_in: TaskSubmit,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        return ProjectWorkflowService.submit_task_work(db, task_id, sub_in, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/tasks/{task_id}/review", response_model=TaskOut)
def review_task(
    task_id: int,
    review_in: TaskReview,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager)
):
    try:
        return ProjectWorkflowService.review_task(db, task_id, review_in, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# Notifications
@router.get("/notifications", response_model=List[NotificationOut])
def get_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(Notification).filter(Notification.user_id == current_user.id).order_by(Notification.created_at.desc()).limit(20).all()


@router.patch("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == current_user.id).first()
    if n:
        n.is_read = True
        db.commit()
    return {"success": True}


# Support Tickets
@router.post("/tickets", response_model=SupportTicketOut)
def create_support_ticket(
    ticket_in: SupportTicketCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    client_id = current_user.tenant_id
    if not client_id:
        first_c = db.query(Client).first()
        client_id = first_c.id if first_c else 1

    initial_messages = [{
        "sender": current_user.full_name,
        "message": ticket_in.initial_message,
        "timestamp": "Just now"
    }]

    ticket = SupportTicket(
        client_id=client_id,
        user_id=current_user.id,
        subject=ticket_in.subject,
        category=ticket_in.category,
        priority=ticket_in.priority,
        messages_json=json.dumps(initial_messages)
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/tickets/my", response_model=List[SupportTicketOut])
def get_user_tickets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role.name == "client":
        return db.query(SupportTicket).filter(SupportTicket.client_id == current_user.tenant_id).all()
    return db.query(SupportTicket).all()
