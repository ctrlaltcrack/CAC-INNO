import json
from sqlalchemy import text
from app.database.base import Base
from app.database.session import engine, SessionLocal
from app.core.security import get_password_hash
from app.models.user import User, Role
from app.models.content import Service, Industry, PortfolioProject
from app.models.ai import AIProvider, AIModel, AIAgent, KnowledgeBase, KBDocument
from app.models.technology import Technology, TechnologyDomain, InternRoleTrack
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
            "ALTER TABLE technologies ADD COLUMN subcategory VARCHAR(100) DEFAULT 'General'",
            "ALTER TABLE intern_role_tracks ADD COLUMN subdomain VARCHAR(100)",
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

        # 3. Seed Comprehensive Technologies Divided by Domain & Subdomain
        # Tuple format: (Name, Domain / category, Subdomain / subcategory, Description)
        tech_catalog = [
            # --- DOMAIN 1: Artificial Intelligence (AI) & Subsets ---
            # Machine Learning (ML)
            ("Scikit-learn", "Artificial Intelligence (AI)", "Machine Learning (ML)", "Classical supervised & unsupervised ML pipelines"),
            ("XGBoost & LightGBM", "Artificial Intelligence (AI)", "Machine Learning (ML)", "Gradient boosted decision trees for tabular & risk modeling"),
            ("Feature Engineering & Statistical ML", "Artificial Intelligence (AI)", "Machine Learning (ML)", "Feature stores, hypothesis testing, anomaly & churn modeling"),
            ("Time-Series & Predictive Analytics", "Artificial Intelligence (AI)", "Machine Learning (ML)", "Forecasting, Prophet, ARIMA, and demand prediction"),
            # Deep Learning (DL)
            ("PyTorch", "Artificial Intelligence (AI)", "Deep Learning (DL)", "Deep neural networks, custom autograd, vision & NLP training"),
            ("TensorFlow & Keras", "Artificial Intelligence (AI)", "Deep Learning (DL)", "Production deep learning models & TFLite deployment"),
            ("CNNs, RNNs & Transformer Architectures", "Artificial Intelligence (AI)", "Deep Learning (DL)", "Attention mechanisms, sequence modeling & representation learning"),
            ("ONNX & TensorRT Optimization", "Artificial Intelligence (AI)", "Deep Learning (DL)", "Low-latency GPU/edge model quantization and acceleration"),
            # Natural Language Processing (NLP)
            ("NLP Text Classification, NER & Sentiment", "Artificial Intelligence (AI)", "Natural Language Processing (NLP)", "Named entity recognition, intent parsing & text mining"),
            ("Tokenization & Semantic Embeddings", "Artificial Intelligence (AI)", "Natural Language Processing (NLP)", "BPE/WordPiece tokenizers, Sentence-Transformers & dense vectors"),
            ("spaCy & NLTK", "Artificial Intelligence (AI)", "Natural Language Processing (NLP)", "Linguistic pipelines, POS tagging & dependency parsing"),
            ("Speech & Audio AI (Whisper / TTS)", "Artificial Intelligence (AI)", "Natural Language Processing (NLP)", "Automatic speech recognition and voice synthesis"),
            # Large Language Models (LLMs)
            ("LLM Prompt Engineering & Structured Outputs", "Artificial Intelligence (AI)", "Large Language Models (LLMs)", "System prompting, chain-of-thought & JSON schema enforcement"),
            ("RAG (Retrieval-Augmented Generation)", "Artificial Intelligence (AI)", "Large Language Models (LLMs)", "Hybrid BM25 + vector retrieval, chunking, reranking & citations"),
            ("LLM Fine-Tuning (PEFT, LoRA & QLoRA)", "Artificial Intelligence (AI)", "Large Language Models (LLMs)", "Parameter-efficient domain adaptation & instruction tuning"),
            ("LLM Inference (vLLM, Ollama & TGI)", "Artificial Intelligence (AI)", "Large Language Models (LLMs)", "High-throughput local and cloud LLM serving"),
            ("LLM Evaluation, Guardrails & Safety", "Artificial Intelligence (AI)", "Large Language Models (LLMs)", "Hallucination metrics, RAGAS, NeMo/Guardrails & red-teaming"),
            # Hugging Face Ecosystem
            ("Hugging Face Transformers", "Artificial Intelligence (AI)", "Hugging Face Ecosystem", "Pretrained encoder/decoder models, pipelines & AutoClasses"),
            ("Hugging Face Datasets & Tokenizers", "Artificial Intelligence (AI)", "Hugging Face Ecosystem", "Streaming arrow datasets & fast Rust-backed tokenizers"),
            ("Hugging Face Diffusers", "Artificial Intelligence (AI)", "Hugging Face Ecosystem", "Generative image/audio diffusion pipelines & ControlNet"),
            ("Hugging Face PEFT, TRL & Accelerate", "Artificial Intelligence (AI)", "Hugging Face Ecosystem", "RLHF/DPO alignment, SFTTrainer & multi-GPU distributed training"),
            ("Hugging Face Hub, Spaces & Gradio", "Artificial Intelligence (AI)", "Hugging Face Ecosystem", "Model versioning, model cards & interactive AI demos"),
            # Autonomous AI Agents
            ("LangChain & LangGraph", "Artificial Intelligence (AI)", "Autonomous AI Agents", "Stateful agent graphs, tool routing & memory workflows"),
            ("Multi-Agent Orchestration (CrewAI & AutoGen)", "Artificial Intelligence (AI)", "Autonomous AI Agents", "Collaborative role-playing autonomous agent teams"),
            ("LlamaIndex Agent & Data Workflows", "Artificial Intelligence (AI)", "Autonomous AI Agents", "Event-driven document agents and query engines"),
            ("Tool Calling, Function Calling & MCP", "Artificial Intelligence (AI)", "Autonomous AI Agents", "Model Context Protocol servers, sandboxed APIs & human-in-the-loop"),
            # Computer Vision & Multimodal AI
            ("OpenCV", "Artificial Intelligence (AI)", "Computer Vision & Multimodal", "Real-time image processing, video streams & contour analysis"),
            ("YOLO Object Detection & Segmentation", "Artificial Intelligence (AI)", "Computer Vision & Multimodal", "Real-time industrial defect & spatial object detection"),
            ("OCR & Document AI (LayoutLM / Tesseract)", "Artificial Intelligence (AI)", "Computer Vision & Multimodal", "Invoice, PDF, form & medical document parsing"),
            ("Vision-Language Models (CLIP / LLaVA)", "Artificial Intelligence (AI)", "Computer Vision & Multimodal", "Multimodal visual question answering & zero-shot classification"),

            # --- DOMAIN 2: Python Ecosystem (Core & Advanced) ---
            # Core Python
            ("Python", "Python Ecosystem", "Core Python", "Core Python syntax, control flow, functions, OOP & standard library"),
            ("Python Data Structures & Algorithms", "Python Ecosystem", "Core Python", "Collections, iterators, algorithmic complexity & clean code"),
            ("NumPy & Pandas", "Python Ecosystem", "Core Python", "Vectorized numerical computing, DataFrames & ETL wrangling"),
            ("Pytest & Python Unit Testing", "Python Ecosystem", "Core Python", "Fixtures, mocking, coverage & automated regression suites"),
            # Advanced Python
            ("Advanced Python: AsyncIO & Concurrency", "Python Ecosystem", "Advanced Python", "Async/await event loops, threading, multiprocessing & GIL optimization"),
            ("Advanced Python: Typing & Pydantic v2", "Python Ecosystem", "Advanced Python", "Generics, Protocols, runtime schema validation & serialization"),
            ("Advanced Python: Decorators, Generators & Metaclasses", "Python Ecosystem", "Advanced Python", "Context managers, descriptors, lazy evaluation & metaprogramming"),
            ("Advanced Python: Profiling, Cython & Packaging", "Python Ecosystem", "Advanced Python", "Memory/CPU profiling, C extensions, Poetry/uv & wheel publishing"),

            # --- DOMAIN 3: Web & Backend Frameworks ---
            # Python Web Frameworks
            ("FastAPI", "Web & Backend Frameworks", "Python Web Frameworks", "High-performance async REST/OpenAPI microservices"),
            ("Flask", "Web & Backend Frameworks", "Python Web Frameworks", "Lightweight WSGI web applications & REST blueprints"),
            ("Django", "Web & Backend Frameworks", "Python Web Frameworks", "Batteries-included full-stack Python web framework & ORM"),
            ("Django REST Framework (DRF)", "Web & Backend Frameworks", "Python Web Frameworks", "Enterprise serializers, viewsets & token authentication"),
            ("SQLAlchemy & Alembic", "Web & Backend Frameworks", "Python Web Frameworks", "Python SQL toolkit, ORM modeling & schema migrations"),
            ("Celery & Redis Queues", "Web & Backend Frameworks", "Python Web Frameworks", "Distributed background workers & scheduled task pipelines"),
            ("Streamlit", "Web & Backend Frameworks", "Python Web Frameworks", "Rapid data science and AI analytics web apps"),
            # Node.js & Enterprise Backend Frameworks
            ("Node.js", "Web & Backend Frameworks", "Node.js & Enterprise Frameworks", "Event-driven JavaScript runtime for scalable network apps"),
            ("Express.js & NestJS", "Web & Backend Frameworks", "Node.js & Enterprise Frameworks", "Modular Node/TypeScript REST & microservice architectures"),
            ("Spring Boot", "Web & Backend Frameworks", "Node.js & Enterprise Frameworks", "Enterprise Java microservices & Spring Security"),
            ("GraphQL & gRPC", "Web & Backend Frameworks", "Node.js & Enterprise Frameworks", "Typed schema APIs and high-speed protobuf RPC"),

            # --- DOMAIN 4: Programming Languages ---
            ("TypeScript", "Programming Languages", "Application & Systems Languages", "Statically typed superset of JavaScript for large-scale apps"),
            ("JavaScript (ES6+)", "Programming Languages", "Application & Systems Languages", "Modern browser and full-stack scripting language"),
            ("Java", "Programming Languages", "Application & Systems Languages", "Object-oriented JVM enterprise programming"),
            ("C / C++", "Programming Languages", "Application & Systems Languages", "High-performance systems, embedded & CUDA inference kernels"),
            ("Go (Golang)", "Programming Languages", "Application & Systems Languages", "Compiled cloud-native concurrency and microservices"),
            ("Rust", "Programming Languages", "Application & Systems Languages", "Memory-safe high-performance systems & AI tooling"),
            ("SQL", "Programming Languages", "Application & Systems Languages", "Relational querying, window functions & query optimization"),

            # --- DOMAIN 5: Frontend & Mobile Frameworks ---
            ("React.js", "Frontend & Mobile Frameworks", "Frontend Web", "Component-driven interactive SPA user interfaces"),
            ("Next.js", "Frontend & Mobile Frameworks", "Frontend Web", "Full-stack React SSR, routing & edge rendering"),
            ("Vue.js & Nuxt", "Frontend & Mobile Frameworks", "Frontend Web", "Progressive reactive frontend framework"),
            ("Angular", "Frontend & Mobile Frameworks", "Frontend Web", "Enterprise TypeScript frontend platform"),
            ("HTML5, CSS3 & Tailwind CSS", "Frontend & Mobile Frameworks", "Frontend Web", "Responsive design systems, animations & accessibility"),
            ("Flutter (Dart)", "Frontend & Mobile Frameworks", "Mobile Apps", "Cross-platform iOS, Android & desktop native apps"),
            ("React Native", "Frontend & Mobile Frameworks", "Mobile Apps", "Cross-platform mobile apps with React"),

            # --- DOMAIN 6: Databases & Vector Stores ---
            ("PostgreSQL", "Databases & Vector Stores", "Relational & NoSQL Databases", "ACID enterprise relational database & JSONB"),
            ("SQLite", "Databases & Vector Stores", "Relational & NoSQL Databases", "Embedded zero-config transactional SQL engine"),
            ("MySQL", "Databases & Vector Stores", "Relational & NoSQL Databases", "Relational web database management"),
            ("MongoDB & Redis", "Databases & Vector Stores", "Relational & NoSQL Databases", "Document NoSQL store & in-memory caching/pub-sub"),
            ("FAISS & ChromaDB", "Databases & Vector Stores", "Vector Databases (RAG)", "Local & embedded dense vector similarity search"),
            ("Pinecone, Qdrant, Weaviate & pgvector", "Databases & Vector Stores", "Vector Databases (RAG)", "Production vector indexes with metadata filtering"),

            # --- DOMAIN 7: Cloud, DevOps & MLOps ---
            ("AWS Cloud", "Cloud, DevOps & MLOps", "Cloud & Containers", "EC2, S3, Lambda, SageMaker & IAM cloud architecture"),
            ("Google Cloud (GCP) & Azure", "Cloud, DevOps & MLOps", "Cloud & Containers", "Vertex AI, Cloud Run, AKS & multi-cloud services"),
            ("Docker", "Cloud, DevOps & MLOps", "Cloud & Containers", "Container images, multi-stage builds & Docker Compose"),
            ("Kubernetes", "Cloud, DevOps & MLOps", "Cloud & Containers", "Container orchestration, Helm charts & auto-scaling"),
            ("GitHub Actions & CI/CD", "Cloud, DevOps & MLOps", "MLOps & Automation", "Automated build, pytest, security scan & deploy pipelines"),
            ("MLflow, DVC & Weights & Biases", "Cloud, DevOps & MLOps", "MLOps & Automation", "Experiment tracking, model registry & dataset versioning"),

            # --- DOMAIN 8: Cyber Security ---
            ("Cyber Security", "Cyber Security", "App, Cloud & AI Security", "Threat intelligence, vulnerability scanning & defensive security"),
            ("OWASP, API Security & Pen-Testing", "Cyber Security", "App, Cloud & AI Security", "JWT/OAuth2 hardening, penetration testing & audit logging"),
            ("LLM Security & Prompt Injection Defense", "Cyber Security", "App, Cloud & AI Security", "AI red-teaming, jailbreak prevention & tenant data isolation"),
        ]

        domain_pairs_seen = set()
        for t_name, t_dom, t_sub, t_desc in tech_catalog:
            domain_pairs_seen.add((t_dom, t_sub))
            existing_t = db.query(Technology).filter(Technology.name == t_name).first()
            if not existing_t:
                db.add(Technology(name=t_name, category=t_dom, subcategory=t_sub, description=t_desc))
            else:
                # Upgrade legacy flat categories to structured Domain + Subdomain
                if not existing_t.subcategory or existing_t.subcategory == "General" or existing_t.category in ("Backend", "AI / ML", "Cloud & DevOps"):
                    existing_t.category = t_dom
                    existing_t.subcategory = t_sub
                    if not existing_t.description:
                        existing_t.description = t_desc
        db.commit()

        for d_name, s_name in sorted(domain_pairs_seen):
            if not db.query(TechnologyDomain).filter(
                TechnologyDomain.domain == d_name,
                TechnologyDomain.subdomain == s_name,
            ).first():
                db.add(TechnologyDomain(domain=d_name, subdomain=s_name))
        db.commit()

        # 4. Seed Default Intern Role Tracks across Domains & Subdomains
        intern_tracks = [
            ("Core & Advanced Python Intern", "Python Ecosystem", "Core & Advanced Python", 3, "OOP, AsyncIO, Pydantic v2, NumPy/Pandas, and Pytest automation", '["Python", "Advanced Python: AsyncIO & Concurrency", "Advanced Python: Typing & Pydantic v2", "Pytest & Python Unit Testing"]'),
            ("Python Backend Intern (FastAPI, Flask & Django)", "Web & Backend Frameworks", "Python Web Frameworks", 3, "REST APIs with FastAPI, Flask, Django/DRF, SQLAlchemy, and PostgreSQL", '["Python", "FastAPI", "Flask", "Django", "SQLAlchemy & Alembic"]'),
            ("AI / ML & Deep Learning Intern", "Artificial Intelligence (AI)", "Machine Learning & Deep Learning", 3, "Scikit-learn, XGBoost, PyTorch, TensorFlow, and model optimization", '["PyTorch", "TensorFlow & Keras", "Scikit-learn", "NumPy & Pandas"]'),
            ("LLM, RAG & Hugging Face Intern", "Artificial Intelligence (AI)", "LLMs & Hugging Face", 3, "Hugging Face Transformers/PEFT, LoRA fine-tuning, RAG pipelines & vector DBs", '["Hugging Face Transformers", "Hugging Face Datasets & Tokenizers", "RAG (Retrieval-Augmented Generation)", "LLM Fine-Tuning (PEFT, LoRA & QLoRA)", "FAISS & ChromaDB"]'),
            ("Autonomous AI Agents Intern", "Artificial Intelligence (AI)", "Autonomous AI Agents", 3, "LangChain, LangGraph, CrewAI, tool calling, and MCP integrations", '["LangChain & LangGraph", "Multi-Agent Orchestration (CrewAI & AutoGen)", "Tool Calling, Function Calling & MCP", "FastAPI"]'),
            ("Full-Stack Web & React Intern", "Frontend & Mobile Frameworks", "Frontend Web", 3, "React.js, Next.js, TypeScript, Tailwind CSS, and Node.js APIs", '["React.js", "Next.js", "TypeScript", "Node.js", "HTML5, CSS3 & Tailwind CSS"]'),
            ("Cloud, DevOps & MLOps Intern", "Cloud, DevOps & MLOps", "Cloud & Containers", 3, "Docker, Kubernetes, AWS Cloud, GitHub Actions CI/CD, and MLflow", '["Docker", "Kubernetes", "AWS Cloud", "GitHub Actions & CI/CD", "MLflow, DVC & Weights & Biases"]'),
            ("Cyber Security & AI Defense Intern", "Cyber Security", "App, Cloud & AI Security", 3, "Pen-testing, OWASP API security, security audits, and LLM guardrails", '["Cyber Security", "OWASP, API Security & Pen-Testing", "LLM Security & Prompt Injection Defense"]'),
        ]
        for ir_title, ir_dom, ir_sub, ir_dur, ir_desc, ir_skills in intern_tracks:
            existing_ir = db.query(InternRoleTrack).filter(InternRoleTrack.title == ir_title).first()
            if not existing_ir:
                db.add(InternRoleTrack(
                    title=ir_title,
                    domain=ir_dom,
                    subdomain=ir_sub,
                    duration_months=ir_dur,
                    description=ir_desc,
                    required_skills_json=ir_skills,
                ))
            elif not existing_ir.subdomain:
                existing_ir.subdomain = ir_sub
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
