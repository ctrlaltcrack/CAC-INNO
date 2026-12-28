import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database.session import SessionLocal
from app.models.content import Service, Enquiry
from app.models.user import User

client = TestClient(app)

def test_public_pages_render():
    """Verify that all public pages (including /register) return 200 OK and render correctly"""
    routes = ["/", "/about", "/services", "/industries", "/products", "/portfolio", "/training", "/contact", "/login", "/register"]
    for route in routes:
        response = client.get(route)
        assert response.status_code == 200, f"Failed on route {route}"
        assert "CAC" in response.text or "CTRL ALT CRAC" in response.text

def test_services_api():
    """Verify listing services via public API"""
    response = client.get("/api/v1/services/")
    assert response.status_code == 200
    services = response.json()
    assert len(services) >= 6
    assert any("Machine Learning" in s["title"] for s in services)

def test_industries_api():
    """Verify listing target industries via public API"""
    response = client.get("/api/v1/industries/")
    assert response.status_code == 200
    industries = response.json()
    assert len(industries) >= 6
    assert any("Healthcare" in ind["name"] for ind in industries)

def test_enquiry_submission_and_lead_scoring():
    """Verify inbound lead submission and automatic qualification scoring"""
    payload = {
        "name": "David Miller",
        "email": "d.miller@globalfintech.com",
        "company": "Global FinTech Partners",
        "industry": "Finance",
        "service_interest": "RAG & Enterprise Document Intelligence",
        "budget": "$30k - $75k",
        "timeline": "Immediate (1-2 weeks)",
        "message": "We need to ingest 20,000 internal loan disclosures into a secure, tenant-isolated vector store with page citations."
    }
    response = client.post("/api/v1/enquiries/public", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "d.miller@globalfintech.com"
    # Should be auto-qualified due to high budget and immediate timeline
    assert data["lead_score"] >= 70
    assert data["status"] == "qualified"

def test_ai_agent_chat():
    """Verify AI Agent chat response and tool execution"""
    payload = {
        "message": "What is the estimated budget and timeline for an enterprise AI assistant?",
        "agent_code": "website_support"
    }
    response = client.post("/api/v1/agents/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "reply" in data
    assert data["agent_code"] == "website_support"
    assert data["latency_ms"] > 0

def test_rag_query_engine():
    """Verify RAG retrieval over company knowledge base"""
    payload = {
        "query": "What are the core value proposition and delivery pillars of CAC?",
        "top_k": 2
    }
    response = client.post("/api/v1/knowledge-bases/query", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert len(data["sources"]) > 0
    assert "doc_title" in data["sources"][0]

def test_auth_login():
    """Verify user login and JWT issuance"""
    payload = {
        "email": "admin@cac-innovations.com",
        "password": "Admin@123456"
    }
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["user"]["email"] == "admin@cac-innovations.com"


def test_ceo_portal_strict_isolation():
    """Verify Super Admin is not authenticated as CEO on /ceo, while CEO is"""
    client.cookies.clear()
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@cac-innovations.com", "password": "Admin@123456", "login_type": "admin"}
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]
    client.cookies.clear()

    ceo_page_as_admin = client.get("/ceo", headers={"Authorization": f"Bearer {admin_token}"})
    assert ceo_page_as_admin.status_code == 200
    assert "Authorize Executive Session" in ceo_page_as_admin.text
    assert "Executive Project Finalization Gateway" not in ceo_page_as_admin.text

    ceo_login = client.post(
        "/api/v1/auth/login",
        json={"email": "ceo@cac-innovations.com", "password": "Ceo@123456", "is_ceo_portal": True}
    )
    assert ceo_login.status_code == 200
    assert " " not in ceo_login.cookies.get("access_token", "")

    # Verify browser cookie alone authenticates /ceo without Authorization header
    ceo_page_via_cookie = client.get("/ceo")
    assert ceo_page_via_cookie.status_code == 200
    assert "Executive Project Finalization Gateway" in ceo_page_via_cookie.text
    client.cookies.clear()


def test_manager_quick_add_project_without_preexisting_client():
    """Verify POST /manager/projects/add safely resolves or creates a client without failing on client_id=1"""
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@cac-innovations.com", "password": "Admin@123456", "login_type": "admin"}
    )
    token = admin_login.json()["access_token"]
    resp = client.post(
        "/manager/projects/add",
        data={"title": "Internal R&D Evaluation Harness", "description": "Automated benchmark runner"},
        headers={"Authorization": f"Bearer {token}"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert "/manager?success=ProjectCreated" in resp.headers["location"]
    client.cookies.clear()


def test_complete_client_ceo_admin_team_payment_github_flow():
    """End-to-end verification of:
    1. Client self-registration (/register) with initial project
    2. Admin provisions Developer & Intern (with technologies)
    3. Admin assigns Developer/Intern + Project Cost (INR) & submits to CEO
    4. CEO approves project & approves Admin-assigned tasks
    5. Mediated communication: Dev/Intern <-> Admin <-> Client (direct cross-channel blocked)
    6. Dev/Intern submits GitHub link & completion message to Admin -> Admin approves & updates Client
    7. GitHub link stays strictly withheld from Client until payment screenshot is uploaded & approved
    8. Client accepts delivery -> Admin requests payment -> Client uploads screenshot -> Admin approves -> GitHub link unlocked for Client
    """
    client.cookies.clear()

    # 1. Client self-registers via shared link
    reg_res = client.post(
        "/api/v1/auth/register-client",
        json={
            "full_name": "Kiran Mehta",
            "company_name": "Mehta Retail AI Pvt Ltd",
            "email": "kiran@mehtaretail.in",
            "password": "ClientPass@2026",
            "industry": "Retail",
            "project_title": "Smart Inventory & Invoice RAG Platform",
            "project_description": "Automated supplier invoice parsing and inventory forecasting portal.",
        },
    )
    assert reg_res.status_code == 201
    client_token = reg_res.json()["access_token"]
    client_headers = {"Authorization": f"Bearer {client_token}"}
    client.cookies.clear()

    client_projs = client.get("/api/v1/projects/", headers=client_headers).json()
    assert len(client_projs) == 1
    proj_id = client_projs[0]["id"]
    assert client_projs[0]["status"] == "pending_admin_assignment"
    assert client_projs[0]["is_finalized"] is False

    # Log in Admin & CEO
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@cac-innovations.com", "password": "Admin@123456", "login_type": "admin"},
    ).json()["access_token"]
    client.cookies.clear()
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    ceo_token = client.post(
        "/api/v1/auth/login",
        json={"email": "ceo@cac-innovations.com", "password": "Ceo@123456", "is_ceo_portal": True},
    ).json()["access_token"]
    client.cookies.clear()
    ceo_headers = {"Authorization": f"Bearer {ceo_token}"}

    # 2. Admin provisions Developer (with Technology) & Intern (with Technology)
    dev_res = client.post(
        "/api/v1/auth/users",
        headers=admin_headers,
        json={
            "full_name": "Vikram Dev",
            "email": "vikram.dev@cac-innovations.com",
            "password": "DevLogin@2026",
            "role_name": "employee",
            "title": "Python & FastAPI Developer",
            "department": "Backend Engineering",
            "skills": ["Python", "FastAPI", "PyTorch"],
        },
    )
    assert dev_res.status_code == 201
    dev_id = dev_res.json()["id"]

    intern_res = client.post(
        "/api/v1/auth/users",
        headers=admin_headers,
        json={
            "full_name": "Sneha Intern",
            "email": "sneha.intern@cac-innovations.com",
            "password": "InternLogin@2026",
            "role_name": "intern",
            "title": "AI / ML Research Intern",
            "department": "AI / ML",
            "skills": ["PyTorch", "Python"],
        },
    )
    assert intern_res.status_code == 201
    intern_id = intern_res.json()["id"]

    dev_token = client.post(
        "/api/v1/auth/login",
        json={"email": "vikram.dev@cac-innovations.com", "password": "DevLogin@2026", "login_type": "employee"},
    ).json()["access_token"]
    client.cookies.clear()
    dev_headers = {"Authorization": f"Bearer {dev_token}"}

    intern_token = client.post(
        "/api/v1/auth/login",
        json={"email": "sneha.intern@cac-innovations.com", "password": "InternLogin@2026", "login_type": "intern"},
    ).json()["access_token"]
    client.cookies.clear()
    intern_headers = {"Authorization": f"Bearer {intern_token}"}

    # 3. Admin assigns Developer & Intern + Project Cost (₹85,000) and forwards to CEO
    sub_ceo_res = client.post(
        f"/api/v1/projects/{proj_id}/submit-to-ceo",
        headers=admin_headers,
        json={"developer_ids": [dev_id], "intern_ids": [intern_id], "project_cost": "₹85,000"},
    )
    assert sub_ceo_res.status_code == 200
    assert sub_ceo_res.json()["submitted_to_ceo"] is True
    assert sub_ceo_res.json()["status"] == "pending_ceo_approval"
    assert sub_ceo_res.json()["budget"] == "₹85,000"

    # Verify CEO portal displays Client, Cost, and Assigned Developer/Intern
    ceo_html = client.get("/ceo", headers=ceo_headers)
    assert ceo_html.status_code == 200
    assert "Mehta Retail AI Pvt Ltd" in ceo_html.text
    assert "Vikram Dev" in ceo_html.text
    assert "Sneha Intern" in ceo_html.text

    # 4. CEO approves the Project
    ceo_proj_ok = client.post(
        f"/api/v1/projects/{proj_id}/ceo-decision",
        headers=ceo_headers,
        json={"approved": True, "notes": "Project team and ₹85,000 scope approved by CEO."},
    )
    assert ceo_proj_ok.status_code == 200
    assert ceo_proj_ok.json()["is_finalized"] is True
    assert ceo_proj_ok.json()["status"] == "in_progress"

    # 5. Admin assigns tasks to Developer & Intern -> CEO approves the tasks
    dev_task_res = client.post(
        "/api/v1/projects/tasks",
        headers=admin_headers,
        json={
            "project_id": proj_id,
            "title": "Build Invoice OCR & FastAPI Endpoint",
            "description": "Implement PyTorch/OCR invoice parser and REST endpoints",
            "assigned_to_id": dev_id,
            "priority": "High",
        },
    )
    assert dev_task_res.status_code == 200
    dev_task_id = dev_task_res.json()["id"]
    assert dev_task_res.json()["ceo_approved"] is False

    ceo_task_ok = client.post(
        f"/api/v1/projects/tasks/{dev_task_id}/ceo-approve",
        headers=ceo_headers,
    )
    assert ceo_task_ok.status_code == 200
    assert ceo_task_ok.json()["ceo_approved"] is True

    # 6. Mediated Relay Communication (Dev/Intern <-> Admin <-> Client)
    # Direct cross-channel attempts must be forbidden (403)
    assert client.post(
        f"/api/v1/projects/{proj_id}/messages",
        headers=dev_headers,
        json={"channel": "admin_client", "content": "Direct ping to client"},
    ).status_code == 403
    assert client.post(
        f"/api/v1/projects/{proj_id}/messages",
        headers=client_headers,
        json={"channel": "team_admin", "content": "Direct ping to devs"},
    ).status_code == 403

    # Intern asks Admin for GST field format -> Admin asks Client -> Client confirms -> Admin shares with Team
    q_intern = client.post(
        f"/api/v1/projects/{proj_id}/messages",
        headers=intern_headers,
        json={"channel": "team_admin", "content": "Do supplier invoices include GSTIN in header or footer?"},
    )
    assert q_intern.status_code == 201

    q_to_client = client.post(
        f"/api/v1/projects/{proj_id}/messages",
        headers=admin_headers,
        json={
            "channel": "admin_client",
            "content": "Clarification needed: Do your supplier invoices list GSTIN in the header or footer?",
            "message_type": "relayed_to_client",
            "relayed_from_id": q_intern.json()["id"],
        },
    )
    assert q_to_client.status_code == 201

    ans_client = client.post(
        f"/api/v1/projects/{proj_id}/messages",
        headers=client_headers,
        json={"channel": "admin_client", "content": "GSTIN is always in the top-right header block."},
    )
    assert ans_client.status_code == 201

    relay_to_team = client.post(
        f"/api/v1/projects/{proj_id}/messages",
        headers=admin_headers,
        json={
            "channel": "team_admin",
            "content": "Confirmed with Client: GSTIN is always in the top-right header block.",
            "message_type": "relayed_to_team",
            "relayed_from_id": ans_client.json()["id"],
        },
    )
    assert relay_to_team.status_code == 201

    # Verify channel isolation on GET /messages
    dev_visible_msgs = client.get(f"/api/v1/projects/{proj_id}/messages", headers=dev_headers).json()
    assert all(m["channel"] == "team_admin" for m in dev_visible_msgs)
    assert any("top-right header block" in m["content"] for m in dev_visible_msgs)

    client_visible_msgs = client.get(f"/api/v1/projects/{proj_id}/messages", headers=client_headers).json()
    assert all(m["channel"] == "admin_client" for m in client_visible_msgs)

    # 7. Developer finishes task & submits GitHub link to Admin (auto-sends task_completed message)
    secret_github_url = "https://github.com/ctrlaltcrack/mehta-retail-rag-deliverable"
    sub_work = client.post(
        f"/api/v1/projects/tasks/{dev_task_id}/submit",
        headers=dev_headers,
        json={
            "pr_url": secret_github_url,
            "branch_name": "main",
            "submission_notes": "All invoice OCR endpoints & unit tests completed.",
        },
    )
    assert sub_work.status_code == 200
    assert sub_work.json()["status"] == "Under Review"

    # Admin verifies & approves GitHub submission
    rev_work = client.post(
        f"/api/v1/projects/tasks/{dev_task_id}/review",
        headers=admin_headers,
        json={"status": "Approved", "review_feedback": "Verified code & tests. Ready for client acceptance."},
    )
    assert rev_work.status_code == 200
    assert rev_work.json()["status"] == "Approved"

    # 8. Admin updates Client & mentions Project Cost (₹85,000) — GitHub link MUST remain locked!
    upd_client = client.post(
        f"/api/v1/projects/{proj_id}/admin-client-update",
        headers=admin_headers,
        json={
            "project_cost": "₹85,000",
            "deliverable_github_url": secret_github_url,
            "update_summary": "Your Smart Inventory & Invoice RAG Platform is complete and verified by Admin.",
        },
    )
    assert upd_client.status_code == 200

    # Verify Client CANNOT see GitHub link yet (API + HTML)
    locked_proj = client.get(f"/api/v1/projects/{proj_id}", headers=client_headers).json()
    assert locked_proj["repo_url"] is None
    assert locked_proj["tasks"][0]["pr_url"] is None
    locked_html = client.get("/client", headers=client_headers).text
    assert secret_github_url not in locked_html
    assert "GitHub Deliverable Link Locked" in locked_html

    # 9. Client accepts completed work -> Admin confirms & requests payment completion
    acc_res = client.post(
        f"/api/v1/projects/{proj_id}/client-accept",
        headers=client_headers,
        json={"acceptance_note": "Looks great! Ready to complete ₹85,000 payment."},
    )
    assert acc_res.status_code == 200
    assert acc_res.json()["client_accepted"] is True

    req_pay = client.post(
        f"/api/v1/projects/{proj_id}/request-payment",
        headers=admin_headers,
        json={"project_cost": "₹85,000", "payment_instructions": "Please transfer ₹85,000 via UPI/NEFT and upload screenshot."},
    )
    assert req_pay.status_code == 200
    assert req_pay.json()["payment_status"] == "payment_requested"

    # 10. Client uploads payment screenshot image
    fake_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    up_shot = client.post(
        f"/api/v1/projects/{proj_id}/payment-screenshot",
        headers=client_headers,
        files={"screenshot": ("upi_receipt.png", fake_png, "image/png")},
        data={"payment_reference": "UTR9988776655"},
    )
    assert up_shot.status_code == 200
    assert up_shot.json()["payment_status"] == "screenshot_uploaded"
    assert up_shot.json()["repo_url"] is None  # Still locked until Admin approves screenshot!
    screenshot_url = up_shot.json()["payment_screenshot_url"]

    # Admin inspects uploaded screenshot (200 OK), Developer is denied (403)
    assert client.get(screenshot_url, headers=admin_headers).status_code == 200
    assert client.get(screenshot_url, headers=dev_headers).status_code == 403

    # 11. Admin approves payment screenshot -> GitHub link automatically unlocked for Client!
    ver_pay = client.post(
        f"/api/v1/projects/{proj_id}/verify-payment",
        headers=admin_headers,
        json={"approved": True, "github_url": secret_github_url, "admin_note": "UPI UTR9988776655 verified!"},
    )
    assert ver_pay.status_code == 200
    assert ver_pay.json()["payment_status"] == "approved"
    assert ver_pay.json()["github_link_released"] is True

    unlocked_proj = client.get(f"/api/v1/projects/{proj_id}", headers=client_headers).json()
    assert unlocked_proj["repo_url"] == secret_github_url

    unlocked_html = client.get("/client", headers=client_headers).text
    assert secret_github_url in unlocked_html
    assert "Payment Verified — GitHub Deliverable Unlocked" in unlocked_html

    # Also verify Admin, Developer, and Intern portals render 200 OK with all new workflow data
    assert client.get("/admin", headers=admin_headers).status_code == 200
    assert client.get("/employee", headers=dev_headers).status_code == 200
    assert client.get("/intern", headers=intern_headers).status_code == 200
    client.cookies.clear()


def test_technology_domains_subdomains_and_expanded_catalog():
    """Verify 75+ seeded skills divided across AI subsets, Core/Advanced Python, Web Frameworks, and Admin custom Domain/Subdomain creation."""
    client.cookies.clear()
    techs = client.get("/api/v1/technologies/").json()
    assert len(techs) >= 70

    domains = {t["category"] for t in techs}
    subdomains = {t["subcategory"] for t in techs}
    names = {t["name"] for t in techs}

    for expected_dom in (
        "Artificial Intelligence (AI)",
        "Python Ecosystem",
        "Web & Backend Frameworks",
        "Programming Languages",
        "Frontend & Mobile Frameworks",
        "Databases & Vector Stores",
        "Cloud, DevOps & MLOps",
        "Cyber Security",
    ):
        assert expected_dom in domains

    for expected_sub in (
        "Machine Learning (ML)",
        "Deep Learning (DL)",
        "Natural Language Processing (NLP)",
        "Large Language Models (LLMs)",
        "Hugging Face Ecosystem",
        "Autonomous AI Agents",
        "Core Python",
        "Advanced Python",
        "Python Web Frameworks",
    ):
        assert expected_sub in subdomains

    for expected_skill in (
        "FastAPI",
        "Flask",
        "Django",
        "Hugging Face Transformers",
        "LangChain & LangGraph",
        "RAG (Retrieval-Augmented Generation)",
        "Advanced Python: AsyncIO & Concurrency",
    ):
        assert expected_skill in names

    # Admin adds a brand-new Domain & Subdomain with initial skills
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@cac-innovations.com", "password": "Admin@123456", "login_type": "admin"},
    ).json()["access_token"]
    client.cookies.clear()
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    dom_res = client.post(
        "/api/v1/technologies/domains",
        headers=admin_headers,
        json={
            "domain": "Robotics & Edge AI",
            "subdomain": "ROS2 & Sensor Fusion",
            "description": "Autonomous mobile robotics middleware",
            "initial_skills": ["ROS2 Humble", "Gazebo Simulation"],
        },
    )
    assert dom_res.status_code == 201
    assert dom_res.json()["domain"] == "Robotics & Edge AI"
    assert dom_res.json()["subdomain"] == "ROS2 & Sensor Fusion"

    admin_html = client.get("/admin", headers=admin_headers).text
    assert "Robotics &amp; Edge AI" in admin_html or "Robotics & Edge AI" in admin_html
    assert "ROS2 &amp; Sensor Fusion" in admin_html or "ROS2 & Sensor Fusion" in admin_html
    assert "ROS2 Humble" in admin_html
    client.cookies.clear()



