// API Configuration
const API_BASE_URL = "http://localhost:5000/api";

// State
let state = {
  currentUser: null,
  token: localStorage.getItem("edutrack_token"),
  courses: [],
  enrollments: [],
  certificates: [],
  currentPage: "home",
};

// ============================================
// API HELPERS
// ============================================

async function apiCall(endpoint, method = "GET", data = null) {
  const options = {
    method,
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
  };

  if (state.token) {
    options.headers["Authorization"] = `Bearer ${state.token}`;
  }

  if (data) {
    options.body = JSON.stringify(data);
  }

  try {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, options);
    const responseData = await response.json();

    if (!response.ok) {
      console.error("API Error:", responseData);
      throw new Error(responseData.message || "API Error");
    }

    return responseData;
  } catch (error) {
    console.error("API Call Error:", error);
    throw error;
  }
}

// ============================================
// AUTHENTICATION
// ============================================

async function handleAuth() {
  const email = document.getElementById("emailInput").value.trim();
  const name = document.getElementById("nameInput").value.trim() || "Learner";

  if (!email) {
    alert("Please enter your email");
    return;
  }

  try {
    const result = await apiCall("/auth/register", "POST", { email, name });

    state.token = result.token;
    state.currentUser = result.user;

    localStorage.setItem("edutrack_token", state.token);
    localStorage.setItem("edutrack_user", JSON.stringify(state.currentUser));

    closeAuthModal();
    updateAuthUI();
    await loadUserData();
    showPage("home");
  } catch (error) {
    alert("Error: " + error.message);
  }
}

function logout() {
  state.token = null;
  state.currentUser = null;
  localStorage.removeItem("edutrack_token");
  localStorage.removeItem("edutrack_user");
  updateAuthUI();
  showPage("home");
}

function updateAuthUI() {
  const authBtn = document.getElementById("authBtn");
  const logoutBtn = document.getElementById("logoutBtn");
  const profileLink = document.getElementById("profileLink");
  const dashboardLink = document.getElementById("dashboardLink");

  if (state.currentUser) {
    authBtn.style.display = "none";
    logoutBtn.style.display = "inline-block";
    profileLink.style.display = "list-item";
    dashboardLink.style.display = "list-item";
  } else {
    authBtn.style.display = "inline-block";
    logoutBtn.style.display = "none";
    profileLink.style.display = "none";
    dashboardLink.style.display = "none";
  }
}

// ============================================
// COURSE LOADING
// ============================================

async function loadCourses(difficulty = "all") {
  try {
    const endpoint =
      difficulty === "all" ? "/courses" : `/courses?difficulty=${difficulty}`;

    const result = await apiCall(endpoint);
    state.courses = result.courses;
    renderCourseGrid();
  } catch (error) {
    console.error("Error loading courses:", error);
    alert("Failed to load courses");
  }
}

async function initializeDemo() {
  try {
    await apiCall("/init-demo", "POST");
    await loadCourses();
  } catch (error) {
    // Demo data might already exist, try loading anyway
    await loadCourses();
  }
}

// ============================================
// RENDERING
// ============================================

function renderCourseGrid() {
  const grid = document.getElementById("courseGrid");

  if (!grid) return;

  grid.innerHTML = state.courses
    .map(
      (course) => `
    <div class="course-card" onclick="showCourseDetail(${course.id})">
      <div class="course-card-header">${course.emoji}</div>
      <div class="course-card-body">
        <h3 class="course-card-title">${course.title}</h3>
        <div class="course-card-meta">
          <span class="course-tag ${course.difficulty}">${course.difficulty.charAt(0).toUpperCase() + course.difficulty.slice(1)}</span>
          <span class="course-tag" style="background:rgba(79,143,255,0.1); color:var(--accent); border:1px solid rgba(79,143,255,0.2);">${course.video_count} lessons</span>
        </div>
        <p class="course-card-desc">${course.description}</p>
        <div class="course-card-stats">
          <span>${state.enrollments.some((e) => e.course_id === course.id) ? "Enrolled" : "Not enrolled"}</span>
          <span style="color:var(--accent);">→</span>
        </div>
      </div>
    </div>
  `,
    )
    .join("");
}

async function showCourseDetail(courseId) {
  if (!state.currentUser) {
    openAuthModal();
    return;
  }

  try {
    const courseData = await apiCall(`/courses/${courseId}`);
    const progressData = await apiCall(`/progress/${courseId}`);

    const isEnrolled = state.enrollments.some((e) => e.course_id === courseId);

    const content = document.getElementById("courseDetailContent");
    content.innerHTML = `
      <div class="course-detail-header">
        <div style="font-size: 48px; margin-bottom: 16px;">${courseData.emoji}</div>
        <h2 class="course-detail-title">${courseData.title}</h2>
        <div class="course-detail-meta">
          <span>${courseData.video_count} lectures</span>
          <span>Difficulty: ${courseData.difficulty.charAt(0).toUpperCase() + courseData.difficulty.slice(1)}</span>
          <span>${courseData.duration} hours total</span>
        </div>
        <p class="course-detail-desc">${courseData.description}</p>
        ${
          isEnrolled
            ? `
          <div class="course-progress-section">
            <div class="course-progress-label">
              <span class="course-progress-label-left">Course Progress</span>
              <span class="course-progress-label-right">${progressData.completed} / ${progressData.total}</span>
            </div>
            <div class="progress-bar" style="height: 12px;">
              <div class="progress-fill" style="width: ${progressData.progress_percent}%"></div>
            </div>
          </div>
        `
            : ""
        }
      </div>

      <div style="margin-bottom: 40px;">
        <h3 class="section-title" style="font-size: 20px; margin-bottom: 20px;">Lecture Videos</h3>
        <div class="video-list">
          ${progressData.videos
            .map(
              (video) => `
            <div class="video-item ${video.completed ? "completed" : ""}" onclick="toggleVideoComplete(${video.id}, ${courseId})">
              <div class="video-checkbox"></div>
              <div class="video-info">
                <div class="video-title">${video.title}</div>
                <div class="video-duration">${video.duration}</div>
              </div>
            </div>
          `,
            )
            .join("")}
        </div>
      </div>

      ${
        !isEnrolled
          ? `
        <button class="enroll-btn" onclick="enrollCourse(${courseId})">Enroll & Start Tracking</button>
      `
          : progressData.progress_percent === 100
            ? `
        <div style="padding: 20px; background: rgba(0,229,192,0.1); border: 1px solid rgba(0,229,192,0.2); border-radius: 12px; text-align: center;">
          <p style="color: var(--accent3); margin-bottom: 16px; font-weight: 600;">🎓 Course completed! Your certificate has been generated.</p>
          <button class="btn-primary" onclick="viewCertificates()">View Certificate</button>
        </div>
      `
            : ""
      }
    `;

    showPage("courseDetail");
  } catch (error) {
    alert("Error: " + error.message);
  }
}

async function enrollCourse(courseId) {
  try {
    await apiCall("/enrollments", "POST", { course_id: courseId });
    await loadEnrollments();
    await showCourseDetail(courseId);
  } catch (error) {
    alert("Error: " + error.message);
  }
}

async function toggleVideoComplete(videoId, courseId) {
  try {
    const response = await apiCall("/progress/toggle", "POST", {
      video_id: videoId,
    });

    if (response.course_completed && response.certificate) {
      showCompletionCelebration();
      await loadCertificates();
      await loadEnrollments();
    }

    await showCourseDetail(courseId);
  } catch (error) {
    alert("Error: " + error.message);
  }
}

// ============================================
// DATA LOADING
// ============================================

async function loadUserData() {
  try {
    const result = await apiCall("/auth/me");
    state.currentUser = result.user;
    await loadEnrollments();
    await loadCertificates();
    updateCounts();
  } catch (error) {
    console.error("Error loading user data:", error);
  }
}

async function loadEnrollments() {
  try {
    const result = await apiCall("/enrollments");
    state.enrollments = result.enrollments;
  } catch (error) {
    console.error("Error loading enrollments:", error);
  }
}

async function loadCertificates() {
  try {
    const result = await apiCall("/certificates");
    state.certificates = result.certificates;
    updateCounts();
  } catch (error) {
    console.error("Error loading certificates:", error);
  }
}

function updateCounts() {
  const courseCount = document.getElementById("courseCount");
  const certCount = document.getElementById("certCount");

  if (courseCount) courseCount.textContent = state.courses.length;
  if (certCount) certCount.textContent = state.certificates.length;
}

// ============================================
// PAGE NAVIGATION
// ============================================

function showPage(pageId) {
  document
    .querySelectorAll(".page")
    .forEach((p) => p.classList.remove("active"));
  const page = document.getElementById(pageId);
  if (page) {
    page.classList.add("active");
    state.currentPage = pageId;

    // Load data for specific pages
    if (pageId === "dashboard" && state.currentUser) {
      renderDashboard();
    } else if (pageId === "profile" && state.currentUser) {
      renderProfile();
    } else if (pageId === "catalog") {
      renderCourseGrid();
    }
  }

  window.scrollTo(0, 0);
}

function scrollToElement(elementId) {
  showPage(elementId);
}

function goBack() {
  history.back();
}

// ============================================
// MODALS
// ============================================

function openAuthModal() {
  document.getElementById("authModal").classList.add("active");
  document.getElementById("emailInput").focus();
}

function closeAuthModal() {
  document.getElementById("authModal").classList.remove("active");
}

function showCompletionCelebration() {
  const modal = document.getElementById("completionModal");
  modal.classList.add("active");

  const confettiContainer = document.getElementById("confetti");
  confettiContainer.innerHTML = "";

  for (let i = 0; i < 30; i++) {
    const piece = document.createElement("div");
    piece.className = "confetti-piece";
    piece.style.left = Math.random() * 100 + "%";
    piece.style.background = ["#4f8fff", "#7b5fff", "#00e5c0"][
      Math.floor(Math.random() * 3)
    ];
    piece.style.animationDelay = Math.random() * 0.5 + "s";
    confettiContainer.appendChild(piece);
  }
}

function closeCelebration() {
  document.getElementById("completionModal").classList.remove("active");
}

// ============================================
// DASHBOARD & PROFILE
// ============================================

async function renderDashboard() {
  if (!state.currentUser) {
    showPage("home");
    return;
  }

  try {
    const stats = await apiCall("/stats");

    document.getElementById("userGreeting").textContent =
      `Welcome, ${state.currentUser.name}!`;

    const statsGrid = document.getElementById("statsGrid");
    statsGrid.innerHTML = `
      <div class="stat-card">
        <div class="stat-value">${stats.certificates_count}</div>
        <div class="stat-label">Certificates</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">${stats.enrollments_count}</div>
        <div class="stat-label">Active Courses</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">${stats.videos_completed}</div>
        <div class="stat-label">Videos Completed</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">${stats.average_progress.toFixed(0)}%</div>
        <div class="stat-label">Avg Progress</div>
      </div>
    `;

    // Active courses
    const activeCoursesList = document.getElementById("activeCoursesList");
    activeCoursesList.innerHTML =
      state.enrollments
        .map(
          (enrollment) => `
      <div class="active-course-item" onclick="showCourseDetail(${enrollment.course_id})">
        <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
          <span style="font-size: 24px;">${enrollment.course.emoji}</span>
          <div class="course-name" style="margin: 0;">${enrollment.course.title}</div>
        </div>
        <div class="progress-bar">
          <div class="progress-fill" style="width: ${enrollment.progress}%"></div>
        </div>
        <div style="display: flex; justify-content: space-between; font-size: 12px; color: var(--text-muted);">
          <span>${enrollment.progress.toFixed(0)}% complete</span>
        </div>
      </div>
    `,
        )
        .join("") ||
      '<p style="color: var(--text-muted);">No active courses.</p>';

    // Certificates
    const certList = document.getElementById("certificatesList");
    certList.innerHTML =
      state.certificates.length === 0
        ? '<p style="color: var(--text-muted);">Complete courses to earn certificates.</p>'
        : state.certificates
            .map(
              (cert) => `
        <div class="certificate-card" onclick="downloadCertificate(${cert.id})">
          <div class="cert-glow-line"></div>
          <div class="cert-label">Certificate of Completion</div>
          <div class="cert-name">${cert.user_name}</div>
          <div class="cert-course">${cert.course_title}</div>
          <div class="cert-id">ID: ${cert.cert_id}</div>
        </div>
      `,
            )
            .join("");
  } catch (error) {
    console.error("Error rendering dashboard:", error);
  }
}

async function renderProfile() {
  if (!state.currentUser) {
    showPage("home");
    return;
  }

  const profileContent = document.getElementById("profileContent");
  profileContent.innerHTML = `
    <div style="max-width: 600px; margin: 0 auto;">
      <div style="display: flex; align-items: center; gap: 20px; margin-bottom: 40px; padding: 24px; background: var(--bg2); border: 1px solid var(--border); border-radius: 16px;">
        <div style="width: 80px; height: 80px; border-radius: 50%; background: linear-gradient(135deg, var(--accent), var(--accent2)); display: flex; align-items: center; justify-content: center; font-family: var(--font-display); font-weight: 800; font-size: 32px; color: #fff;">
          ${state.currentUser.name.charAt(0).toUpperCase()}
        </div>
        <div style="flex: 1;">
          <h2 style="font-family: var(--font-display); font-size: 24px; font-weight: 800; color: #fff; margin-bottom: 4px;">${state.currentUser.name}</h2>
          <p style="color: var(--text-muted); font-size: 13px;">edutrack.io/@${state.currentUser.email.split("@")[0]}</p>
        </div>
      </div>

      ${
        state.certificates.length > 0
          ? `
        <div>
          <h3 class="section-title" style="font-size: 18px; margin-bottom: 16px;">Certificates Earned</h3>
          <div style="display: flex; flex-wrap: wrap; gap: 8px;">
            ${state.certificates
              .map(
                (cert) => `
              <span class="mock-tag green" style="cursor: pointer;" onclick="downloadCertificate(${cert.id})">🎓 ${cert.course_title}</span>
            `,
              )
              .join("")}
          </div>
        </div>
      `
          : ""
      }
    </div>
  `;

  showPage("profile");
}

async function viewCertificates() {
  await renderDashboard();
}

async function downloadCertificate(certId) {
  try {
    window.open(`${API_BASE_URL}/certificates/${certId}/download`, "_blank");
  } catch (error) {
    alert("Error: " + error.message);
  }
}

// ============================================
// FILTER HANDLING
// ============================================

function setupFilterButtons() {
  document.querySelectorAll(".filter-btn").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      document
        .querySelectorAll(".filter-btn")
        .forEach((b) => b.classList.remove("active"));
      e.target.classList.add("active");

      const filter = e.target.dataset.filter;
      await loadCourses(filter);
    });
  });
}

// ============================================
// INITIALIZATION
// ============================================

document.addEventListener("DOMContentLoaded", async () => {
  // Check if token exists
  if (state.token) {
    try {
      const result = await apiCall("/auth/me");
      state.currentUser = result.user;
      updateAuthUI();
      await loadUserData();
    } catch (error) {
      localStorage.removeItem("edutrack_token");
      state.token = null;
    }
  }

  updateAuthUI();

  // Setup event listeners
  document.getElementById("authBtn").addEventListener("click", openAuthModal);
  document.getElementById("logoutBtn").addEventListener("click", logout);
  document
    .getElementById("submitAuthBtn")
    .addEventListener("click", handleAuth);

  document.getElementById("emailInput").addEventListener("keypress", (e) => {
    if (e.key === "Enter") handleAuth();
  });

  document.getElementById("nameInput").addEventListener("keypress", (e) => {
    if (e.key === "Enter") handleAuth();
  });

  // Navigation
  document.querySelectorAll("nav a").forEach((link) => {
    link.addEventListener("click", (e) => {
      e.preventDefault();
      const href = link.getAttribute("href");
      const pageId = href.substring(1);

      if (pageId === "dashboard" && !state.currentUser) {
        openAuthModal();
        return;
      }

      if (pageId === "profile" && !state.currentUser) {
        openAuthModal();
        return;
      }

      showPage(pageId);
    });
  });

  setupFilterButtons();

  // Initialize demo data and load courses
  await initializeDemo();

  // Cosmos background
  const canvas = document.getElementById("cosmos");
  const ctx = canvas.getContext("2d");

  function resize() {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  }
  resize();
  window.addEventListener("resize", resize);

  const particles = [];
  for (let i = 0; i < 100; i++) {
    particles.push({
      x: Math.random() * window.innerWidth,
      y: Math.random() * window.innerHeight,
      r: Math.random() * 1.5 + 0.2,
      vx: (Math.random() - 0.5) * 0.1,
      vy: (Math.random() - 0.5) * 0.1,
      alpha: Math.random() * 0.6 + 0.1,
      color: ["79, 143, 255", "123, 95, 255", "0, 229, 192"][
        Math.floor(Math.random() * 3)
      ],
    });
  }

  const nebulae = [
    { x: 0.8, y: 0.2, r: 300, color: "79, 143, 255", a: 0.06 },
    { x: 0.1, y: 0.7, r: 280, color: "123, 95, 255", a: 0.05 },
    { x: 0.5, y: 0.9, r: 200, color: "0, 229, 192", a: 0.04 },
  ];

  function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    nebulae.forEach((n) => {
      const grd = ctx.createRadialGradient(
        n.x * canvas.width,
        n.y * canvas.height,
        0,
        n.x * canvas.width,
        n.y * canvas.height,
        n.r,
      );
      grd.addColorStop(0, `rgba(${n.color}, ${n.a})`);
      grd.addColorStop(1, `rgba(${n.color}, 0)`);
      ctx.fillStyle = grd;
      ctx.beginPath();
      ctx.arc(n.x * canvas.width, n.y * canvas.height, n.r, 0, Math.PI * 2);
      ctx.fill();
    });

    particles.forEach((p) => {
      p.x += p.vx;
      p.y += p.vy;
      if (p.x < 0) p.x = canvas.width;
      if (p.x > canvas.width) p.x = 0;
      if (p.y < 0) p.y = canvas.height;
      if (p.y > canvas.height) p.y = 0;

      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${p.color}, ${p.alpha})`;
      ctx.fill();
    });

    for (let i = 0; i < particles.length; i++) {
      for (let j = i + 1; j < particles.length; j++) {
        const dx = particles[i].x - particles[j].x;
        const dy = particles[i].y - particles[j].y;
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < 80) {
          ctx.beginPath();
          ctx.moveTo(particles[i].x, particles[i].y);
          ctx.lineTo(particles[j].x, particles[j].y);
          ctx.strokeStyle = `rgba(79, 143, 255, ${0.08 * (1 - dist / 80)})`;
          ctx.lineWidth = 0.5;
          ctx.stroke();
        }
      }
    }

    requestAnimationFrame(draw);
  }
  draw();

  showPage("home");
});
