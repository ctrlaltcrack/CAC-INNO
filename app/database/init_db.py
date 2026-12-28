import json
from sqlalchemy import text
from app.database.base import Base
from app.database.session import engine, SessionLocal
from app.core.security import get_password_hash
from app.models.user import User, Role
from app.models.content import Service, Industry, PortfolioProject
from app.models.ai import AIProvider, AIModel, AIAgent, KnowledgeBase, KBDocument
from app.models.technology import Technology, InternRoleTrack
# Ensure all ORM models are registered on Base.metadata before create_all
from app.models import client_project as _client_project  # noqa: F401
from app.models import intern as _intern  # noqa: F401
from app.models import audit as _audit  # noqa: F401


def init_database(seed_demo: bool = False):
    Base.metadata.create_all(bind=engine)
    with engine.connect() as conn:
        # Cross-Database Safe Migrations (SQLite & PostgreSQL Compatible)
        for stmt in (
            "ALTER TABLE clients ADD COLUMN manager_id INTEGER REFERENCES users(id)",
            "ALTER TABLE projects ADD COLUMN is_finalized BOOLEAN DEFAULT FALSE",
            "ALTER TABLE projects ADD COLUMN submitted_to_ceo BOOLEAN DEFAULT FALSE",
            "ALTER TABLE projects ADD COLUMN ceo_approval_notes TEXT",
            "ALTER TABLE projects ADD COLUMN assigned_team_json TEXT DEFAULT '[]'",
            "ALTER TABLE projects ADD COLUMN client_update_summary TEXT",
            "ALTER TABLE projects ADD COLUMN client_accepted BOOLEAN DEFAULT FALSE",
            "ALTER TABLE projects ADD COLUMN client_acceptance_note TEXT",
            "ALTER TABLE projects ADD COLUMN payment_status VARCHAR(40) DEFAULT 'unpaid'",
            "ALTER TABLE projects ADD COLUMN payment_screenshot_url VARCHAR(255)",
            "ALTER TABLE projects ADD COLUMN payment_reference VARCHAR(150)",
            "ALTER TABLE projects ADD COLUMN payment_admin_note VARCHAR(255)",
            "ALTER TABLE projects ADD COLUMN github_link_released BOOLEAN DEFAULT FALSE",
            "ALTER TABLE tasks ADD COLUMN ceo_approved BOOLEAN DEFAULT FALSE",
        ):
            try:
                conn.execute(text(stmt))
                conn.commit()
            except Exception:
                conn.rollback()

    db = SessionLocal()
    try:
        # 1. Seed 6 Roles
        roles_data = [
            ("super_admin", "Full platform super administrative access", '["*"]'),
            ("admin", "Business Development, leads, quotes, client onboarding, project creation", '["manage_cms", "manage_crm", "manage_ai", "create_projects", "view_reports"]'),
            ("manager", "Project planning, task allocation, deadlines, workload, reviews, delivery", '["manage_projects", "assign_tasks", "approve_tasks", "review_submissions"]'),
            ("employee", "Senior engineer, development, testing, docs, task reviews", '["view_projects", "edit_tasks", "review_code", "assign_intern_tasks"]'),
            ("intern", "Intern fellowship, assigned tasks, PR submissions, progress notes", '["view_tasks", "submit_tasks", "view_learning"]'),
            ("client", "Client organization dashboard, approved milestones, deliverables, tickets", '["view_client_portal", "create_tickets", "query_kb"]'),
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

        # 2. Seed Root Super Admin & Executive CEO (zero default employee accounts)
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
                is_active=True,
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
                is_active=True,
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
            ("Cyber Security", "Cyber Security", "Threat intelligence, vulnerability scanning, and pen-testing"),
        ]
        for t_name, t_cat, t_desc in tech_catalog:
            if not db.query(Technology).filter(Technology.name == t_name).first():
                db.add(Technology(name=t_name, category=t_cat, description=t_desc))
        db.commit()

        # 4. Seed Default Intern Role Tracks
        intern_tracks = [
            ("Python Backend Intern", "Backend", 3, "REST APIs, FastAPI, database modeling, and unit testing", '["Python", "FastAPI"]'),
            ("AI / ML Research Intern", "AI / ML", 3, "PyTorch neural networks, RAG pipelines, and embeddings", '["PyTorch", "Python"]'),
            ("Cyber Security Intern", "Cyber Security", 3, "Pen-testing, security audits, and threat detection", '["Cyber Security"]'),
            ("Cloud & DevOps Intern", "Cloud & DevOps", 3, "Docker containerization and AWS infrastructure setup", '["Docker", "AWS Cloud"]'),
        ]
        for ir_title, ir_dom, ir_dur, ir_desc, ir_skills in intern_tracks:
            if not db.query(InternRoleTrack).filter(InternRoleTrack.title == ir_title).first():
                db.add(InternRoleTrack(
                    title=ir_title,
                    domain=ir_dom,
                    duration_months=ir_dur,
                    description=ir_desc,
                    required_skills_json=ir_skills,
                ))
        db.commit()

        # 5. Seed Public Service Catalog
        services_data = [
            {
                "slug": "ai-machine-learning",
                "title": "AI & Machine Learning Engineering",
                "short_description": "Predictive analytics, anomaly detection, and tabular/time-series ML pipelines built for production.",
                "full_description": "End-to-end supervised and unsupervised machine learning systems trained on operational and telemetry data, complete with feature validation, model drift monitoring, and REST/FastAPI inference endpoints.",
                "icon": "cpu",
                "deliverables": json.dumps([
                    "Data ingestion & feature engineering pipelines",
                    "Model training, evaluation & hyperparameter tuning",
                    "FastAPI inference service & drift monitoring",
                ]),
                "example_outcome": "Reduced forecast error and manual triage overhead across production workflows.",
                "display_order": 1,
            },
            {
                "slug": "deep-learning-computer-vision",
                "title": "Deep Learning & Computer Vision",
                "short_description": "Automated visual inspection, object detection, OCR, and video analytics for real-world environments.",
                "full_description": "Custom computer vision architectures for defect detection, document OCR, spatial tracking, and automated quality control using PyTorch and optimized inference runtimes.",
                "icon": "eye",
                "deliverables": json.dumps([
                    "Dataset annotation guidelines & augmentation pipeline",
                    "Detection, classification, or OCR vision model",
                    "Latency-benchmarked deployment & QA suite",
                ]),
                "example_outcome": "Accelerated visual inspection throughput with consistent accuracy.",
                "display_order": 2,
            },
            {
                "slug": "nlp-generative-ai",
                "title": "NLP & Generative AI Systems",
                "short_description": "Domain-tuned LLM workflows, structured extraction, summarization, and enterprise assistants.",
                "full_description": "Reliable generative AI applications featuring prompt evaluation harnesses, structured JSON/schema outputs, guardrails, and fallback handling tailored to enterprise business rules.",
                "icon": "sparkles",
                "deliverables": json.dumps([
                    "Task-specific prompting, routing & guardrails",
                    "Automated evaluation set & regression checks",
                    "Observability logs & token/latency tracking",
                ]),
                "example_outcome": "Turned unstructured communications and tickets into structured operational actions.",
                "display_order": 3,
            },
            {
                "slug": "rag-document-intelligence",
                "title": "RAG & Document Intelligence",
                "short_description": "Citation-backed search and Q&A across PDFs, manuals, contracts, and internal knowledge bases.",
                "full_description": "Retrieval-Augmented Generation pipelines combining semantic and keyword retrieval, chunking strategies, tenant access controls, and source citations so teams can verify every answer.",
                "icon": "file-text",
                "deliverables": json.dumps([
                    "Document parsing, chunking & indexing pipeline",
                    "Hybrid retrieval with source passage citations",
                    "Tenant-scoped access & evaluation dashboard",
                ]),
                "example_outcome": "Cut document lookup time from hours to seconds with verifiable citations.",
                "display_order": 4,
            },
            {
                "slug": "ai-agent-development",
                "title": "Autonomous AI Agents",
                "short_description": "Tool-using multi-step agents with approval checkpoints, API integrations, and audit trails.",
                "full_description": "Controlled agentic workflows that plan multi-step tasks, call internal APIs or SQL tools, pause for human approval on high-impact actions, and log every step for auditability.",
                "icon": "bot",
                "deliverables": json.dumps([
                    "Tool schemas, execution limits & state machine",
                    "Human-in-the-loop approval gates",
                    "Full execution trace & audit logging",
                ]),
                "example_outcome": "Automated repetitive multi-system operations while preserving human sign-off.",
                "display_order": 5,
            },
            {
                "slug": "ai-integration-automation",
                "title": "AI Integration & Workflow Automation",
                "short_description": "Seamless integration of AI models and web portals with SQL databases, CRMs, and internal APIs.",
                "full_description": "Production web applications, role-based portals, and automated pipelines connecting FastAPI backends, relational databases, and AI services into cohesive daily operations.",
                "icon": "git-branch",
                "deliverables": json.dumps([
                    "FastAPI backend, database schema & REST APIs",
                    "Role-aware UI/portal integration & webhooks",
                    "Automated tests & deployment documentation",
                ]),
                "example_outcome": "Unified fragmented spreadsheets and manual handoffs into a single workflow.",
                "display_order": 6,
            },
        ]
        for s in services_data:
            if not db.query(Service).filter(Service.slug == s["slug"]).first():
                db.add(Service(**s))
        db.commit()

        # 6. Seed Target Industries
        industries_data = [
            {
                "slug": "healthcare-clinical-ai",
                "name": "Healthcare & Clinical AI",
                "icon": "heart-pulse",
                "summary": "Document intelligence, clinical workflow triage, and structured record extraction designed with human oversight.",
                "solutions_json": json.dumps([
                    "Medical & lab report extraction and summarization",
                    "Patient intake & appointment routing assistants",
                    "Protocol & guideline RAG search for care teams",
                ]),
                "considerations_json": json.dumps([
                    "Human clinician review required for medical decisions",
                    "Strict PHI/PII minimization and tenant isolation",
                ]),
                "display_order": 1,
            },
            {
                "slug": "finance-anti-fraud",
                "name": "Finance & Anti-Fraud",
                "icon": "shield-check",
                "summary": "Anomaly scoring, invoice/document verification, and explainable risk workflows for financial operations.",
                "solutions_json": json.dumps([
                    "Transaction & claim anomaly flagging",
                    "Automated invoice, ledger & contract parsing",
                    "Policy & compliance knowledge retrieval",
                ]),
                "considerations_json": json.dumps([
                    "Explainable signals and audit trails for risk teams",
                    "Role-based access & financial data protection",
                ]),
                "display_order": 2,
            },
            {
                "slug": "cybersecurity-defense",
                "name": "Cyber Security & Defense",
                "icon": "lock",
                "summary": "Threat telemetry classification, alert enrichment, and incident playbook retrieval for security teams.",
                "solutions_json": json.dumps([
                    "Network & IoT/CPS anomaly classification",
                    "Log & alert correlation summaries for analysts",
                    "SOP & runbook retrieval during incident response",
                ]),
                "considerations_json": json.dumps([
                    "Least-privilege access and prompt-injection defenses",
                    "Analyst verification before automated containment",
                ]),
                "display_order": 3,
            },
            {
                "slug": "education-tutoring",
                "name": "Education & EdTech",
                "icon": "graduation-cap",
                "summary": "Curriculum-grounded study assistants, concept explanations, and practice feedback for learners and mentors.",
                "solutions_json": json.dumps([
                    "Syllabus-aligned RAG study & lab guides",
                    "Step-by-step code & concept walkthroughs",
                    "Cohort progress & assignment tracking tools",
                ]),
                "considerations_json": json.dumps([
                    "Guided hints over direct answer-dumping for learning",
                    "Age-appropriate safety filters and privacy controls",
                ]),
                "display_order": 4,
            },
            {
                "slug": "agritech-crop-vision",
                "name": "AgriTech & Crop Vision",
                "icon": "sprout",
                "summary": "Field imagery analysis, advisory retrieval, and sensor-assisted decision support for agriculture.",
                "solutions_json": json.dumps([
                    "Crop & leaf condition visual classification",
                    "Agronomy guide & weather/advisory Q&A",
                    "Regional yield & resource tracking dashboards",
                ]),
                "considerations_json": json.dumps([
                    "Accounts for lighting, seasonal & regional variation",
                    "Clear confidence indicators for field operators",
                ]),
                "display_order": 5,
            },
            {
                "slug": "smart-manufacturing",
                "name": "Smart Manufacturing",
                "icon": "factory",
                "summary": "Visual quality inspection, equipment maintenance logs, and operational SOP assistants on the shop floor.",
                "solutions_json": json.dumps([
                    "Surface defect & assembly checks via vision",
                    "Maintenance manual & fault-code retrieval",
                    "Shift handover & production metric summaries",
                ]),
                "considerations_json": json.dumps([
                    "Low-latency checks suited to line speeds",
                    "Operator override & fallback SOPs on line stops",
                ]),
                "display_order": 6,
            },
        ]
        for ind in industries_data:
            if not db.query(Industry).filter(Industry.slug == ind["slug"]).first():
                db.add(Industry(**ind))
        db.commit()

        # 7. Seed Featured Portfolio Case Studies
        if db.query(PortfolioProject).count() == 0:
            portfolio_data = [
                {
                    "slug": "enterprise-rag-knowledge-hub",
                    "title": "Citation-Backed Enterprise Knowledge & SOP Assistant",
                    "client_name": "Enterprise Operations Partner",
                    "industry_name": "Smart Manufacturing",
                    "challenge": "Teams spent excessive time searching scattered PDFs, SOPs, and operational notes with inconsistent answers.",
                    "solution": "Built a FastAPI + SQLite/vector-backed RAG pipeline with chunked document indexing, source citations, and a web query interface.",
                    "tech_stack_json": json.dumps(["FastAPI", "Python", "SQLite", "RAG", "HTML/JS"]),
                    "outcomes_json": json.dumps([
                        "Instant passage-level citations for every response",
                        "Centralized searchable knowledge base across teams",
                    ]),
                    "image_url": None,
                    "is_featured": True,
                },
                {
                    "slug": "iot-cps-anomaly-detection",
                    "title": "IoT & Cyber-Physical Anomaly Classification Pipeline",
                    "client_name": "Applied Security & Telemetry Initiative",
                    "industry_name": "Cyber Security & Defense",
                    "challenge": "High-volume sensor and telemetry streams made manual detection of anomalous or malicious behavior slow and error-prone.",
                    "solution": "Implemented data preprocessing, feature engineering, and supervised ML classification workflows to flag abnormal telemetry patterns.",
                    "tech_stack_json": json.dumps(["Python", "NumPy", "Pandas", "Scikit-learn", "FastAPI"]),
                    "outcomes_json": json.dumps([
                        "Automated classification of normal vs. anomalous events",
                        "Repeatable evaluation metrics and threshold tuning",
                    ]),
                    "image_url": None,
                    "is_featured": True,
                },
                {
                    "slug": "multi-portal-workflow-platform",
                    "title": "Role-Based Multi-Portal Operations & Task Platform",
                    "client_name": "CTRL ALT CRAC INNOVATIONS",
                    "industry_name": "Enterprise Operations",
                    "challenge": "Tracking leads, projects, milestones, tasks, and role permissions across separate spreadsheets caused delays and visibility gaps.",
                    "solution": "Engineered a unified FastAPI and SQLite web platform with role-based portals, project finalization workflows, and audit logs.",
                    "tech_stack_json": json.dumps(["FastAPI", "SQLAlchemy", "SQLite", "Jinja2", "JavaScript"]),
                    "outcomes_json": json.dumps([
                        "Single source of truth for projects, tasks & audit history",
                        "Role-separated workflows across leadership, staff & clients",
                    ]),
                    "image_url": None,
                    "is_featured": True,
                },
            ]
            for p in portfolio_data:
                db.add(PortfolioProject(**p))
            db.commit()

        # 8. Seed Public Enterprise Knowledge Base & Company Overview Docs (for RAG)
        kb_public = db.query(KnowledgeBase).filter(KnowledgeBase.name == "CAC Innovation Enterprise Knowledge Base").first()
        if not kb_public:
            kb_public = KnowledgeBase(
                name="CAC Innovation Enterprise Knowledge Base",
                description="Verified company capabilities, architecture standards, security guidelines, and service catalog.",
                tenant_id=None,
                is_active=True,
            )
            db.add(kb_public)
            db.commit()
            db.refresh(kb_public)

        if db.query(KBDocument).filter(KBDocument.kb_id == kb_public.id).count() == 0:
            doc1_content = (
                "CTRL ALT CRAC INNOVATIONS (CAC INNOVATION), founded in 2021, is an enterprise AI engineering firm. "
                "Our core value proposition: We design and deliver practical AI-powered applications, "
                "intelligent agents, and automation systems that help organizations improve customer experience, "
                "streamline operations, and make better use of their data. "
                "Our three delivery pillars are AI Solutions & Services, AI Products & Innovation, and Research, Development & Training. "
                "Service packages start from ₹5,000 up to ₹10,00,000 depending on project scope and enterprise complexity. "
                "We provide full lifecycle project delivery: lead generation -> project execution -> quality review -> client delivery -> support."
            )
            doc2_content = (
                "CTRL ALT CRAC INNOVATIONS Architecture Blueprint: "
                "The tech stack is built on FastAPI, SQLAlchemy, Pydantic, and SQLite3 (PostgreSQL production-ready). "
                "The platform features 6 distinct connected roles: Super Admin, Admin/BD, Manager, Employee, Intern, and Client. "
                "Every resource operation is strictly tenant-isolated and verified by role-based access control."
            )
            for title, content in [
                ("Company Overview & 3 Pillars", doc1_content),
                ("Architecture & 6-Role System", doc2_content),
            ]:
                db.add(KBDocument(
                    kb_id=kb_public.id,
                    title=title,
                    content_text=content,
                    chunks_json=json.dumps([content]),
                    status="indexed",
                ))
            db.commit()

        # 9. Seed Default Internal AI Provider, Model & Agents
        provider = db.query(AIProvider).filter(AIProvider.name == "cac_internal_engine").first()
        if not provider:
            provider = AIProvider(name="cac_internal_engine", provider_type="internal", is_active=True)
            db.add(provider)
            db.commit()
            db.refresh(provider)

        if not db.query(AIModel).filter(AIModel.name == "cac-neural-v2").first():
            db.add(AIModel(
                name="cac-neural-v2",
                provider_id=provider.id,
                context_window=128000,
                is_default=True,
                cost_tier="standard",
            ))
            db.commit()

        agents_data = [
            {
                "agent_code": "website_support",
                "name": "CAC Strategic Assistant",
                "description": "Answers visitor queries on AI services, calculates project quotes, and assists consultation bookings.",
                "role_mission": "Serve as front-line AI engineer for CTRL ALT CRAC INNOVATIONS.",
                "system_instructions": "You represent CTRL ALT CRAC INNOVATIONS. Guide potential clients through services and calculate project ranges.",
                "permitted_tools_json": json.dumps(["calculate_estimate", "knowledge_search", "schedule_consultation"]),
                "requires_human_approval": False,
                "is_active": True,
            },
            {
                "agent_code": "project_planner",
                "name": "AI Project & Task Planner",
                "description": "Breaks down approved client project scopes into milestones, employee assignments, and supervised intern tasks.",
                "role_mission": "Generate task dependency graphs and estimated durations.",
                "system_instructions": "Analyze requirements and create structured sprint breakdowns with acceptance rubrics.",
                "permitted_tools_json": json.dumps(["generate_project_plan", "knowledge_search"]),
                "requires_human_approval": False,
                "is_active": True,
            },
        ]
        for a in agents_data:
            if not db.query(AIAgent).filter(AIAgent.agent_code == a["agent_code"]).first():
                db.add(AIAgent(**a))
        db.commit()

    finally:
        db.close()


if __name__ == "__main__":
    init_database()
    print("Database initialized clean with default catalog, technologies, KB & intern tracks!")
