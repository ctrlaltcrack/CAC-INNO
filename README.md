# 🚀 CTRL ALT CRAC INNOVATIONS (CAC INNOVATION)
### *Integrated Business Management & AI Delivery Platform*

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.14-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![SQLite3](https://img.shields.io/badge/SQLite3-Embedded%20Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0+-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)](https://www.sqlalchemy.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-AI%2FML%20Ready-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)](https://pytorch.org/)
[![Pricing](https://img.shields.io/badge/Services-₹5,000%20to%20₹10,00,000-10b981?style=for-the-badge)](#2-how-to-utilize-cac-innovation-services--pricing)

---

## 📖 1. Complete Business Lifecycle Architecture

**CTRL ALT CRAC INNOVATIONS (CAC INNOVATION)** (est. 2021) is an integrated AI solutions, autonomous agent workflow, and enterprise delivery platform connecting client discovery, engineering sprints, quality gates, and ongoing support in one unified system.

```mermaid
flowchart LR
    A["1. Client Inquiry"] --> B["2. AI Lead Qualification"]
    B --> C["3. Client Onboarding"]
    C --> D["4. Executive Finalization & Sprint Planning"]
    D --> E["5. Task Allocation (Devs & Interns)"]
    E --> F["6. Code Submission (GitHub PR)"]
    F --> G["7. Quality Approval Gate"]
    G --> H["8. Client Milestone Delivery & Invoice"]
    H --> I["9. Support & AI Maintenance"]
```

---

## 💼 2. How to Utilize CAC Innovation Services & Pricing

CAC Innovation offers modular AI engineering, RAG document intelligence, autonomous agents, and full-stack software services **starting from ₹5,000 up to ₹10,00,000 (INR)**.

### Step-by-Step Guide for Clients & Organizations

1. **Explore the Service & Industry Catalogue (`/services` & `/industries`)**
   - Review our 6 core delivery offerings:
     - **AI & Machine Learning Engineering**: Predictive analytics, anomaly classification, and REST inference services.
     - **Deep Learning & Computer Vision**: Visual defect inspection, OCR, object detection, and edge/cloud vision models.
     - **NLP & Generative AI Systems**: Domain-tuned LLM workflows, structured JSON extraction, summarization, and guardrails.
     - **RAG & Document Intelligence**: Citation-backed Q&A across PDFs, manuals, SOPs, and enterprise knowledge bases.
     - **Autonomous AI Agents**: Multi-step tool-using agents with human-in-the-loop approval checkpoints and audit logs.
     - **AI Integration & Workflow Automation**: Custom FastAPI backends, role-based web portals, and database/CRM integrations.
2. **Consult the Interactive AI Assistant & RAG Sandbox (`/products` or Bottom-Right Chat Widget)**
   - Ask technical scoping questions, verify capabilities against our indexed knowledge base, and request instant preliminary project estimates.
3. **Submit a Project Proposal Brief (`/` or `/contact`)**
   - Fill out the **Consultation & Proposal Brief** form with your organization details, target service, desired delivery timeline, and budget range (**₹5,000 – ₹10,00,000**).
   - Our AI qualification engine immediately scores and prioritizes your inquiry for our solutions team.
4. **Track Delivery in Your Dedicated Client Workspace (`/client`)**
   - Upon onboarding, you receive dedicated **Client Stakeholder** login credentials for `/login` (Role: `Client Stakeholder`).
   - Inside `/client`, you can track real-time milestone completion percentages, inspect approved deliverables, view milestone invoices, query tenant-scoped knowledge bases, and open support tickets.

### 💰 Service Pricing & Engagement Tiers (₹5,000 – ₹10,00,000)

| Tier | Price Range (INR) | Ideal For | Included Deliverables |
|---|---|---|---|
| **Starter AI & Automation** | **₹5,000 – ₹25,000** | Small businesses, rapid PoCs, single-workflow automation | Website AI chatbot widget, prompt pipelines, basic automation scripts, quick API setup |
| **Growth RAG & ML Pipelines** | **₹25,000 – ₹1,00,000** | Document-heavy teams & focused ML/vision tasks | Custom RAG document indexing with passage citations, OCR/vision or tabular ML microservice |
| **Professional Full-Stack AI** | **₹1,00,000 – ₹3,50,000** | Production web applications & multi-role business portals | End-to-end FastAPI + SQL platform, custom role dashboards, fine-tuned ML/LLM pipelines, test suite |
| **Enterprise Autonomous Systems** | **₹3,50,000 – ₹10,00,000** | Mission-critical multi-agent & high-compliance deployments | Multi-agent orchestration, human approval gates, cybersecurity/telemetry analytics, cloud deployment & SLA support |

### 🔌 Utilizing Public REST & AI APIs (`/docs`)

Developers and partner systems can also interact directly via our OpenAPI endpoints:

- **List Active Services:** `GET /api/v1/services/`
- **List Industry Solutions:** `GET /api/v1/industries/`
- **Submit a Project Brief:** `POST /api/v1/enquiries/public`
- **Chat with CAC AI Assistant:** `POST /api/v1/agents/chat`
- **Query RAG Knowledge Base:** `POST /api/v1/knowledge-bases/query`

---

## 👥 3. Connected Role Workspaces & Access Governance

The platform enforces backend role-based access control (RBAC) so each participant accesses only their designated workspace:

| Role | Responsibilities | Workspace Route |
|---|---|---|
| **Client** | Reviewing approved milestones & deliverables, tracking invoices, opening support tickets | `/client` |
| **Intern (AI Fellow)** | Completing assigned learning & development tasks, submitting GitHub PR links, receiving mentor feedback | `/intern` |
| **Employee / Senior Dev** | Core module development, PR submission, technical documentation, mentoring interns | `/employee` |
| **Manager / Project Lead** | Sprint planning, task allocation, workload management, code review & delivery approvals | `/manager` |
| **Internal Operations** | Platform administration, client onboarding, and executive project governance | Restricted internal gateways |

> **Security Note:** There are zero public default staff accounts. All client and team credentials are provisioned privately by authorized organization administrators and are never stored in public repository documentation.

---

## 🤖 4. Role-Aware AI Assistant & Specialized Copilots

The CAC AI Assistant adapts dynamically to the user's context:

- **Visitors & Prospective Clients**: Explains service offerings, retrieves cited answers from the CAC Knowledge Base, and estimates project budgets (**₹5,000 – ₹10,00,000**).
- **Client Stakeholders**: Answers questions strictly scoped to approved project milestones, deliverables, and support workflows.
- **Engineering & Delivery Teams**: Assists with sprint task breakdowns, Pytest test templates, code review checklists, and intern mentorship guidance.

---

## 📂 5. Project Structure

```
CAC/
├── app/
│   ├── main.py                     # FastAPI application & lifespan initialization
│   ├── core/                       # Configuration, JWT/cookie security & RBAC dependencies
│   ├── database/                   # SQLAlchemy base, SQLite/PostgreSQL session & catalog seeding
│   ├── models/                     # ORM models (Users, Services, Projects, Tasks, AI, Interns, Audit)
│   ├── schemas/                    # Pydantic v2 request/response validation schemas
│   ├── services/                   # CRM scoring, project workflow & AI/RAG service engines
│   ├── routers/                    # 11 /api/v1 REST routers + Jinja2 web portal router
│   ├── static/                     # Responsive CSS design system, UI logic & floating AI chat widget
│   └── templates/                  # Public pages & role-scoped workspace templates
├── docs/
│   └── OPERATIONS_AND_USER_GUIDE.md
├── tests/                          # Isolated Pytest API & workflow test suite (20 tests)
├── .env.example                    # Environment variable template
├── pytest.ini                      # Pytest runner configuration
└── requirements.txt                # Python package dependencies
```

---

## ⚡ 6. Running Locally & Testing

### Install Dependencies
```bash
pip install -r requirements.txt
```

### Start the FastAPI Server
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- **Public Website**: `http://127.0.0.1:8000`
- **Unified Portal Sign-In**: `http://127.0.0.1:8000/login`
- **Interactive OpenAPI Docs**: `http://127.0.0.1:8000/docs`

### Run Automated Tests
```bash
pytest -v
```

---

## 📜 License & Compliance

Copyright &copy; 2021–2026 **CTRL ALT CRAC INNOVATIONS (CAC INNOVATION)**. All rights reserved.
