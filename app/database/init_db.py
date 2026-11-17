import json
from datetime import datetime, timezone
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.database.base import Base
from app.database.session import engine, SessionLocal
from app.core.security import get_password_hash
from app.models.user import User, Role
from app.models.content import Service, Industry, PortfolioProject, Enquiry
from app.models.client_project import (
    Client, Project, Milestone, Task, Notification, Invoice, SupportTicket
)
from app.models.ai import AIProvider, AIModel, AIAgent, KnowledgeBase, KBDocument
from app.models.intern import InternBatch, InternTask, InternSubmission
from app.models.technology import Technology, InternRoleTrack

def init_database(seed_demo: bool = False):
    Base.metadata.create_all(bind=engine)
    with engine.connect() as conn:
        # Cross-Database Safe Migrations (SQLite & PostgreSQL Compatible)
        try:
            conn.execute(text("ALTER TABLE clients ADD COLUMN manager_id INTEGER REFERENCES users(id)"))
            conn.commit()
        except Exception:
            pass # Column already exists

        try:
            conn.execute(text("ALTER TABLE projects ADD COLUMN is_finalized BOOLEAN DEFAULT FALSE"))
            conn.commit()
        except Exception:
            pass # Column already exists

    db = SessionLocal()
    try:
        # 1. Seed 6 Roles
        roles_data = [
            ("super_admin", "Full platform super administrative access", '["*"]'),
            ("admin", "Business Development, leads, quotes, client onboarding, project creation", '["manage_cms", "manage_crm", "manage_ai", "create_projects", "view_reports"]'),
            ("manager", "Project planning, task allocation, deadlines, workload, reviews, delivery", '["manage_projects", "assign_tasks", "approve_tasks", "review_submissions"]'),
            ("employee", "Senior engineer, development, testing, docs, task reviews", '["view_projects", "edit_tasks", "review_code", "assign_intern_tasks"]'),
            ("intern", "Intern fellowship, assigned tasks, PR submissions, progress notes", '["view_tasks", "submit_tasks", "view_learning"]'),
            ("client", "Client organization dashboard, approved milestones, deliverables, tickets", '["view_client_portal", "create_tickets", "query_kb"]')
        ]
        roles_map = {}
        for r_name, r_desc, r_perms in roles_data:
            role = db.query(Role).filter(Role.name == r_name).first()
            if not role:
                role = Role(name=r_name, description=r_desc, permissions=r_perms)
                db.add(role)
                db.commit()
                db.refresh(role)
            roles_map[r_name] = role

        # 2. Seed Root Super Admin & Executive CEO (always present)[cite: 4]
        admin_user = db.query(User).filter(User.email == "admin@cac-innovations.com").first()
        if not admin_user:
            admin_user = User(
                email="admin@cac-innovations.com",
                hashed_password=get_password_hash("Admin@123456"),
                full_name="David Sterling",
                title="Director & Super Admin",
                department="Leadership",
                role_id=roles_map["super_admin"].id,
                tenant_id=None,
                is_active=True
            )
            db.add(admin_user)
            db.commit()
            db.refresh(admin_user)

        ceo_user = db.query(User).filter(User.email == "ceo@cac-innovations.com").first()
        if not ceo_user:
            ceo_user = User(
                email="ceo@cac-innovations.com",
                hashed_password=get_password_hash("Ceo@123456"),
                full_name="David Sterling",
                title="Chief Executive Officer (CEO)",
                department="Executive Leadership",
                role_id=roles_map["super_admin"].id,
                tenant_id=None,
                is_active=True
            )
            db.add(ceo_user)
            db.commit()
            db.refresh(ceo_user)

        # 3. Seed Default Technologies for Developer Checkboxes & Project Stacks
        tech_catalog = [
            ("PyTorch", "AI / ML", "Deep learning framework for computer vision and NLP models"),
            ("FastAPI", "Backend", "High-performance Python backend REST API framework"),
            ("Python", "Backend", "Core language for AI scripts and backend services"),
            ("Node.js", "Backend", "JavaScript runtime for asynchronous backend APIs"),
            ("AWS Cloud", "Cloud & DevOps", "Cloud architecture, S3, EC2, and Lambda deployment"),
            ("Docker", "Cloud & DevOps", "Containerization and environment reproducibility"),
            ("Kubernetes", "Cloud & DevOps", "Container orchestration for microservices"),
            ("Cyber Security", "Cyber Security", "Threat intelligence, vulnerability scanning, and pen-testing")
        ]
        for t_name, t_cat, t_desc in tech_catalog:
            existing_tech = db.query(Technology).filter(Technology.name == t_name).first()
            if not existing_tech:
                db.add(Technology(name=t_name, category=t_cat, description=t_desc))
        db.commit()

        # 4. Seed Default Intern Role Tracks
        intern_tracks = [
            ("Python Backend Intern", "Backend", 3, "REST APIs, FastAPI, database modeling, and unit testing", '["Python", "FastAPI"]'),
            ("AI / ML Research Intern", "AI / ML", 3, "PyTorch neural networks, RAG pipelines, and embeddings", '["PyTorch", "Python"]'),
            ("Cyber Security Intern", "Cyber Security", 3, "Pen-testing, security audits, and threat detection", '["Cyber Security"]'),
            ("Cloud & DevOps Intern", "Cloud & DevOps", 3, "Docker containerization and AWS infrastructure setup", '["Docker", "AWS Cloud"]')
        ]
        for ir_title, ir_dom, ir_dur, ir_desc, ir_skills in intern_tracks:
            existing_track = db.query(InternRoleTrack).filter(InternRoleTrack.title == ir_title).first()
            if not existing_track:
                db.add(InternRoleTrack(
                    title=ir_title,
                    domain=ir_dom,
                    duration_months=ir_dur,
                    description=ir_desc,
                    required_skills_json=ir_skills
                ))
        db.commit()

    finally:
        db.close()

if __name__ == "__main__":
    init_database()
    print("Database initialized clean with default technologies & intern tracks[cite: 4, 9]!")