import json
import re
from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy.orm import Session
from app.models.content import Enquiry
from app.models.client_project import Client, Project, Milestone, Task, Notification, Invoice, ProjectMessage
from app.models.user import User, Role
from app.models.audit import AuditLog
from app.schemas.client_project import ConvertLeadRequest, TaskCreate, TaskSubmit, TaskReview, SubmitProjectToCeoRequest

class ProjectWorkflowService:
    @staticmethod
    def create_notification(db: Session, user_id: int, title: str, message: str, link: Optional[str] = None, n_type: str = "general") -> Notification:
        notif = Notification(
            user_id=user_id,
            title=title,
            message=message,
            link=link,
            notification_type=n_type
        )
        db.add(notif)
        db.commit()
        db.refresh(notif)
        return notif

    @classmethod
    def ceo_finalize_project(cls, db: Session, project_id: int, ceo_user: User) -> Project:
        """
        Step 1: CEO finalizes a project. Must be executed by CEO before Admin assignment.
        """
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise ValueError(f"Project #{project_id} not found.")

        project.is_finalized = True
        if project.status in ("pending_ceo_approval", "pending_admin_assignment", "planning"):
            project.status = "in_progress"
        db.commit()
        db.refresh(project)

        # Private Audit Log entry reserved for CEO tracking
        audit = AuditLog(
            user_id=ceo_user.id,
            user_email=ceo_user.email,
            action="CEO_PROJECT_FINALIZED",
            entity="project",
            entity_id=str(project.id),
            details=f"CEO {ceo_user.full_name} finalized project '{project.title}'"
        )
        db.add(audit)
        db.commit()

        return project

    @classmethod
    def convert_lead_to_client_and_project(cls, db: Session, req: ConvertLeadRequest, creator_user: User) -> Project:
        lead = db.query(Enquiry).filter(Enquiry.id == req.lead_id).first()
        if not lead:
            raise ValueError("Lead not found")

        # 1. Generate client code from company name or lead name
        raw_code = (lead.company or lead.name).strip().upper()
        clean_code = re.sub(r'[^A-Z0-9]', '', raw_code)[:12] or "CLIENT"
        code = f"{clean_code}-{lead.id}"

        # 2. Find or create client record
        client = db.query(Client).filter(
            (Client.code == code) | (Client.primary_contact_email == lead.email)
        ).first()
        if not client:
            client = Client(
                name=lead.company or f"{lead.name} Client",
                code=code,
                industry=lead.industry or "Technology",
                primary_contact_name=lead.name,
                primary_contact_email=lead.email,
                tier="Standard Enterprise",
                manager_id=None  # Must be assigned via Admin only after CEO finalization
            )
            db.add(client)
            db.commit()
            db.refresh(client)

        # 3. Create project record (unfinalized by default)
        project = Project(
            client_id=client.id,
            manager_id=None,  # Unassigned until CEO finalizes
            title=req.project_title,
            description=lead.message,
            budget=req.budget or lead.budget,
            target_delivery_date=req.target_delivery_date,
            status="planning",
            is_finalized=False,  # CEO must mark as True first
            progress_percentage=0
        )
        db.add(project)
        db.commit()
        db.refresh(project)

        # 4. Create default milestone 1
        m1 = Milestone(
            project_id=project.id,
            title="Phase 1: Architecture Blueprint & Requirements Specification",
            deliverables="Technical requirement specification, API contract, and repo initialization.",
            status="in_progress"
        )
        db.add(m1)

        # 5. Update lead status to won and link IDs
        lead.status = "won"
        lead.converted_client_id = client.id
        lead.converted_project_id = project.id
        db.commit()

        # Audit log
        audit = AuditLog(
            user_id=creator_user.id,
            user_email=creator_user.email,
            action="LEAD_CONVERTED_TO_PROJECT",
            entity="project",
            entity_id=str(project.id),
            details=f"Lead #{lead.id} converted into Client '{client.name}' and Project '{project.title}' (Pending CEO Finalization)"
        )
        db.add(audit)
        db.commit()

        return project

    @classmethod
    def assign_client_manager(cls, db: Session, client_id: int, manager_id: int, current_user: User) -> Client:
        """
        Step 2: Admin assigns finalized project to Manager.
        Rejects request if the underlying project has NOT been finalized by the CEO.
        """
        client = db.query(Client).filter(Client.id == client_id).first()
        if not client:
            raise ValueError(f"Client #{client_id} not found")

        # Verify that projects associated with this client are finalized by CEO
        unfinalized_projects = [p for p in client.projects if not getattr(p, 'is_finalized', False)]
        if unfinalized_projects:
            raise ValueError(
                f"Cannot assign Manager: Project '{unfinalized_projects[0].title}' must be finalized by the CEO first."
            )

        manager = db.query(User).filter(User.id == manager_id).first()
        if not manager:
            raise ValueError(f"Manager #{manager_id} not found")
        if manager.role.name not in ["manager", "admin", "super_admin"]:
            raise ValueError(f"User '{manager.full_name}' is not a Manager")

        client.manager_id = manager.id

        # Assign manager to client's finalized projects
        for p in client.projects:
            if not p.manager_id:
                p.manager_id = manager.id

        db.commit()
        db.refresh(client)

        # Notify Manager
        cls.create_notification(
            db=db,
            user_id=manager.id,
            title="Client Account Assigned",
            message=f"Admin assigned you as Account Manager for client '{client.name}'.",
            link=f"/manager#client-{client.id}",
            n_type="client_assignment"
        )

        # Audit log
        audit = AuditLog(
            user_id=current_user.id,
            user_email=current_user.email,
            action="CLIENT_ASSIGNED_TO_MANAGER",
            entity="client",
            entity_id=str(client.id),
            details=f"Admin {current_user.full_name} assigned Client '{client.name}' to Manager '{manager.full_name}'"
        )
        db.add(audit)
        db.commit()

        return client

    @classmethod
    def assign_task(cls, db: Session, task_in: TaskCreate, creator_user: User) -> Task:
        """
        Step 3: Manager assigns sub-tasks to Team Members (Developers/Interns).
        Enforces that task belongs to an assigned, CEO-finalized project.
        """
        project = db.query(Project).filter(Project.id == task_in.project_id).first()
        if not project:
            raise ValueError("Project not found")

        if not getattr(project, 'is_finalized', False):
            raise ValueError("Cannot assign tasks: Project is not finalized by the CEO.")

        if creator_user.role.name == "manager" and project.manager_id != creator_user.id:
            raise ValueError("Forbidden: You are not the assigned Project Manager for this project.")

        task = Task(
            project_id=task_in.project_id,
            milestone_id=task_in.milestone_id,
            title=task_in.title,
            description=task_in.description,
            assigned_to_id=task_in.assigned_to_id,
            created_by_id=creator_user.id,
            priority=task_in.priority or "Medium",
            status="Assigned",
            due_date=task_in.due_date,
            repo_url=task_in.repo_url
        )
        db.add(task)
        db.commit()
        db.refresh(task)

        if task_in.assigned_to_id:
            cls.create_notification(
                db=db,
                user_id=task_in.assigned_to_id,
                title="New Task Assigned",
                message=f"Task '{task.title}' has been assigned to you. Priority: {task.priority}.",
                link=f"/portal#task-{task.id}",
                n_type="task_assignment"
            )

        return task

    @classmethod
    def submit_project_to_ceo(
        cls,
        db: Session,
        project_id: int,
        req: SubmitProjectToCeoRequest,
        admin_user: User,
    ) -> Project:
        """Admin assigns Developers & Interns + Project Cost and forwards Client, Project & Team details to CEO for approval."""
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise ValueError(f"Project #{project_id} not found")

        team_entries = []
        member_ids = list(dict.fromkeys((req.developer_ids or []) + (req.intern_ids or [])))
        for uid in member_ids:
            member = db.query(User).filter(User.id == uid).first()
            if not member:
                continue
            try:
                skills = json.loads(member.skills_json or "[]")
            except Exception:
                skills = []
            team_entries.append({
                "id": member.id,
                "full_name": member.full_name,
                "email": member.email,
                "role": member.role.name if member.role else "employee",
                "title": member.title or ("Intern" if (member.role and member.role.name == "intern") else "Developer"),
                "department": member.department or "Engineering",
                "skills": skills,
            })

        project.assigned_team_json = json.dumps(team_entries)
        project.budget = req.project_cost.strip()
        if req.tech_stack:
            project.tech_stack_json = json.dumps(req.tech_stack)
        project.submitted_to_ceo = True
        if not project.is_finalized:
            project.status = "pending_ceo_approval"
        db.commit()
        db.refresh(project)

        # Notify CEO
        ceo_users = db.query(User).filter(User.email == "ceo@cac-innovations.com").all()
        for ceo in ceo_users:
            cls.create_notification(
                db=db,
                user_id=ceo.id,
                title="Project Submitted for CEO Approval",
                message=f"Admin submitted '{project.title}' (Client: {project.client.name if project.client else 'N/A'}, Cost: {project.budget}) with {len(team_entries)} assigned team member(s).",
                link="/ceo",
                n_type="ceo_approval",
            )

        db.add(AuditLog(
            user_id=admin_user.id,
            user_email=admin_user.email,
            action="PROJECT_SUBMITTED_TO_CEO",
            entity="project",
            entity_id=str(project.id),
            details=f"Admin submitted project '{project.title}' (Cost: {project.budget}) with {len(team_entries)} team member(s) to CEO for approval.",
        ))
        db.commit()
        return project

    @classmethod
    def ceo_decide_project(
        cls,
        db: Session,
        project_id: int,
        approved: bool,
        notes: Optional[str],
        ceo_user: User,
    ) -> Project:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise ValueError(f"Project #{project_id} not found")

        project.ceo_approval_notes = notes
        if approved:
            project.is_finalized = True
            project.submitted_to_ceo = True
            project.status = "in_progress"
            action_name = "CEO_PROJECT_FINALIZED"
            msg_text = f"CEO approved project '{project.title}'."
        else:
            project.is_finalized = False
            project.submitted_to_ceo = False
            project.status = "revision_requested"
            action_name = "CEO_PROJECT_REVISION_REQUESTED"
            msg_text = f"CEO requested updates on project '{project.title}': {notes or 'Please review team/scope.'}"

        db.commit()
        db.refresh(project)

        # Notify Admins and Assigned Team
        admins = db.query(User).join(User.role).filter(User.role.has(Role.name.in_(["super_admin", "admin"]))).all()
        for adm in admins:
            if adm.id != ceo_user.id:
                cls.create_notification(db, adm.id, "CEO Project Decision", msg_text, "/admin", "ceo_decision")

        if approved:
            try:
                team = json.loads(project.assigned_team_json or "[]")
            except Exception:
                team = []
            for m in team:
                if m.get("id"):
                    cls.create_notification(
                        db, m["id"], "Project Approved by CEO",
                        f"You are assigned to CEO-approved project '{project.title}'.",
                        "/portal", "project_approved",
                    )

        db.add(AuditLog(
            user_id=ceo_user.id,
            user_email=ceo_user.email,
            action=action_name,
            entity="project",
            entity_id=str(project.id),
            details=msg_text,
        ))
        db.commit()
        return project

    @classmethod
    def ceo_approve_task(cls, db: Session, task_id: int, ceo_user: User) -> Task:
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise ValueError(f"Task #{task_id} not found")

        task.ceo_approved = True
        db.commit()
        db.refresh(task)

        if task.assigned_to_id:
            cls.create_notification(
                db=db,
                user_id=task.assigned_to_id,
                title="Task Approved by CEO",
                message=f"CEO approved your assigned task '{task.title}'. You may proceed and submit your GitHub link when ready.",
                link="/portal",
                n_type="task_approved_ceo",
            )

        db.add(AuditLog(
            user_id=ceo_user.id,
            user_email=ceo_user.email,
            action="CEO_TASK_APPROVED",
            entity="task",
            entity_id=str(task.id),
            details=f"CEO approved task '{task.title}' on project #{task.project_id}",
        ))
        db.commit()
        return task

    @classmethod
    def submit_task_work(cls, db: Session, task_id: int, sub: TaskSubmit, submitter: User) -> Task:
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise ValueError("Task not found")

        task.pr_url = sub.pr_url
        task.branch_name = sub.branch_name
        task.submission_notes = sub.submission_notes
        task.status = "Under Review"
        db.commit()
        db.refresh(task)

        # Record task completion message to Admin in mediated team_admin channel
        sender_role = submitter.role.name if submitter.role else "employee"
        db.add(ProjectMessage(
            project_id=task.project_id,
            channel="team_admin",
            sender_id=submitter.id,
            sender_role=sender_role,
            message_type="task_completed",
            content=f"Task Completed: '{task.title}'. Submitted GitHub link: {sub.pr_url} — Notes: {sub.submission_notes}",
        ))
        db.commit()

        notified_ids = set()
        reviewer_id = task.created_by_id or (task.project.manager_id if task.project else None)
        if reviewer_id:
            notified_ids.add(reviewer_id)
            cls.create_notification(
                db=db,
                user_id=reviewer_id,
                title="Task Completed & GitHub Link Submitted",
                message=f"{submitter.full_name} completed '{task.title}' and submitted GitHub link: {sub.pr_url}",
                link=f"/admin#task-{task.id}",
                n_type="task_submitted",
            )

        admins = db.query(User).join(User.role).filter(User.role.has(Role.name.in_(["super_admin", "admin"]))).all()
        for adm in admins:
            if adm.id not in notified_ids and adm.email != "ceo@cac-innovations.com":
                cls.create_notification(
                    db=db,
                    user_id=adm.id,
                    title="Task Completed & GitHub Link Submitted",
                    message=f"{submitter.full_name} completed '{task.title}' and submitted GitHub link for Admin verification.",
                    link="/admin",
                    n_type="task_submitted",
                )

        return task

    @classmethod
    def review_task(cls, db: Session, task_id: int, review: TaskReview, reviewer: User) -> Task:
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise ValueError("Task not found")

        task.review_feedback = review.review_feedback
        if review.status.lower() in ["approved", "completed"]:
            task.status = "Approved"
            task.approved_by_id = reviewer.id
            if task.pr_url and task.project and not task.project.repo_url:
                task.project.repo_url = task.pr_url
        else:
            task.status = "Changes Requested"

        db.commit()
        db.refresh(task)

        cls.update_project_progress(db, task.project_id)

        if task.assigned_to_id:
            cls.create_notification(
                db=db,
                user_id=task.assigned_to_id,
                title=f"Task {task.status}",
                message=f"Review by {reviewer.full_name}: {review.review_feedback}",
                link=f"/portal#task-{task.id}",
                n_type="review_feedback"
            )

        return task

    @staticmethod
    def update_project_progress(db: Session, project_id: int):
        tasks = db.query(Task).filter(Task.project_id == project_id).all()
        if not tasks:
            return
        completed = sum(1 for t in tasks if t.status in ["Approved", "Completed"])
        pct = int((completed / len(tasks)) * 100)
        proj = db.query(Project).filter(Project.id == project_id).first()
        if proj:
            proj.progress_percentage = pct
            if pct == 100:
                proj.status = "review"
            db.commit()