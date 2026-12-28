// CTRL ALT CRAC INNOVATIONS (CAC INNOVATION) - Main UI Logic

document.addEventListener("DOMContentLoaded", () => {
  // Toast notifications
  window.showToast = (message, type = "success") => {
    const toast = document.createElement("div");
    toast.className = `cac-toast toast-${type}`;
    toast.innerText = message;
    toast.style.cssText = `
      position: fixed;
      top: 20px;
      right: 20px;
      background: ${type === 'success' ? '#10b981' : '#ef4444'};
      color: white;
      padding: 0.75rem 1.25rem;
      border-radius: 8px;
      font-size: 0.88rem;
      font-weight: 600;
      z-index: 10000;
      box-shadow: 0 4px 20px rgba(0,0,0,0.5);
      animation: fadeIn 0.3s ease;
    `;
    document.body.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 4000);
  };

  // Hamburger Mobile/Tablet Menu Toggle
  const navToggle = document.getElementById("navToggle");
  const navLinks = document.getElementById("navLinks");

  if (navToggle && navLinks) {
    navToggle.addEventListener("click", () => {
      navLinks.classList.toggle("active");
      
      const spans = navToggle.querySelectorAll("span");
      if (navLinks.classList.contains("active")) {
        spans[0].style.transform = "rotate(45deg) translate(5px, 5px)";
        spans[1].style.opacity = "0";
        spans[2].style.transform = "rotate(-45deg) translate(5px, -5px)";
      } else {
        spans[0].style.transform = "none";
        spans[1].style.opacity = "1";
        spans[2].style.transform = "none";
      }
    });

    // Close menu when clicking any nav link
    navLinks.querySelectorAll(".nav-link").forEach(link => {
      link.addEventListener("click", () => {
        navLinks.classList.remove("active");
        const spans = navToggle.querySelectorAll("span");
        spans[0].style.transform = "none";
        spans[1].style.opacity = "1";
        spans[2].style.transform = "none";
      });
    });
  }

  // Lead Enquiry Submission Form Handler
  const enquiryForm = document.getElementById("cac-enquiry-form");
  if (enquiryForm) {
    enquiryForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const submitBtn = enquiryForm.querySelector("button[type='submit']");
      const originalText = submitBtn.innerText;
      submitBtn.innerText = "Analyzing Brief with AI...";
      submitBtn.disabled = true;

      const formData = new FormData(enquiryForm);
      const payload = {
        name: formData.get("name"),
        email: formData.get("email"),
        company: formData.get("company") || null,
        industry: formData.get("industry") || null,
        service_interest: formData.get("service_interest") || null,
        budget: formData.get("budget") || null,
        timeline: formData.get("timeline") || null,
        message: formData.get("message")
      };

      try {
        const res = await fetch("/api/v1/enquiries/public", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });

        if (res.ok) {
          const data = await res.json();
          showToast(`Inquiry received! Lead qualification score: ${data.lead_score}/100. Our AI architecture team will contact you shortly.`);
          enquiryForm.reset();
        } else {
          showToast("Failed to submit inquiry. Please check fields.", "error");
        }
      } catch (err) {
        showToast("Network error submitting enquiry.", "error");
      } finally {
        submitBtn.innerText = originalText;
        submitBtn.disabled = false;
      }
    });
  }

  // CEO Login Form Handler (Executive Gateway Authorization)
  const ceoLoginForm = document.getElementById("cac-ceo-login-form");
  if (ceoLoginForm) {
    ceoLoginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = document.getElementById("ceoSubmitBtn");
      btn.disabled = true;
      btn.innerText = "Authorizing Executive Session...";

      const email = document.getElementById("ceoEmail").value.trim();
      const password = document.getElementById("ceoPassword").value;

      try {
        const res = await fetch("/api/v1/auth/login", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email,
            password,
            is_ceo_portal: true
          })
        });

        let data = {};
        try {
          data = await res.json();
        } catch (_) {
          data = { detail: `Server returned status ${res.status}` };
        }

        if (res.ok) {
          showToast("Executive session authorized! Loading Executive Command Center...");
          setTimeout(() => {
            window.location.href = "/ceo";
          }, 400);
        } else {
          showToast(data.detail || "Executive authorization failed", "error");
          btn.disabled = false;
          btn.innerText = "Authorize Executive Session →";
        }
      } catch(err) {
        showToast("Network error during authorization", "error");
        btn.disabled = false;
        btn.innerText = "Authorize Executive Session →";
      }
    });
  }

  // Admin Portal: Toggle skills container when creating a developer/employee account
  const systemRoleSelect = document.getElementById("systemRole") || document.getElementById("roleName");
  const skillsContainer = document.getElementById("skillsContainer");
  if (systemRoleSelect && skillsContainer) {
    systemRoleSelect.addEventListener("change", (e) => {
      if (e.target.value === "employee" || e.target.value === "developer") {
        skillsContainer.style.display = "block";
      } else {
        skillsContainer.style.display = "none";
      }
    });
  }

  // CEO Project Finalization Handler (Reads data-id attribute from button element)
  window.finalizeProject = async (buttonEl) => {
    const projectId = buttonEl.getAttribute("data-id");
    try {
      const res = await fetch(`/api/v1/projects/${projectId}/finalize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" }
      });
      const data = await res.json();
      if (res.ok) {
        showToast(data.message || "Project finalized successfully!", "success");
        setTimeout(() => window.location.reload(), 1000);
      } else {
        showToast(data.detail || "Failed to finalize project", "error");
      }
    } catch (err) {
      showToast("Network error while finalizing project", "error");
    }
  };

  // Admin Project Manager Assignment Handler (Enforces CEO Finalization Check)
  window.assignProjectToManager = async (clientId, managerId) => {
    try {
      const res = await fetch(`/api/v1/projects/assign-manager?client_id=${clientId}&manager_id=${managerId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" }
      });
      const data = await res.json();
      if (res.ok) {
        showToast("Manager assigned successfully!", "success");
        setTimeout(() => window.location.reload(), 1000);
      } else {
        showToast(data.detail || "Assignment blocked: Project requires CEO finalization.", "error");
      }
    } catch (err) {
      showToast("Network error during assignment", "error");
    }
  };

  // Logout handler
  window.handleLogout = async () => {
    try {
      await fetch("/api/v1/auth/logout", { method: "POST" });
      window.location.href = "/login";
    } catch (e) {
      window.location.href = "/login";
    }
  };
});