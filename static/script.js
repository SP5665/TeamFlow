let notificationsViewed = false;

const API = "/api";
const TOKEN_KEY = "teamflow_token";

let token = localStorage.getItem(TOKEN_KEY);
let currentUser = null;

let invitationToken = new URLSearchParams(
    window.location.search
).get("token");

let invitationEmail = null;
let invitationAccountExists = false;

let projects = [];
let users = [];
let tasks = [];

const $ = (id) => document.getElementById(id);

// -------------------- API REQUESTS --------------------

async function request(url, options = {}) {
    const headers = {
        "Content-Type": "application/json",
        ...(options.headers || {})
    };

    if (token && !url.includes("/auth/login") &&
        !url.includes("/auth/register")) {
        headers.Authorization = `Bearer ${token}`;
    }
    const response = await fetch(url, {
        ...options,
        headers
    });

    if (!response.ok) {
        let message = "Something went wrong.";

        try {
            const error = await response.json();
            message = typeof error.detail === "string"
                ? error.detail
                : JSON.stringify(error.detail || error);
        } catch {}

        if (response.status === 401 &&
            token &&
            !url.includes("/auth/login") &&
            !url.includes("/auth/register")) {

            token = null;
            currentUser = null;
            localStorage.removeItem(TOKEN_KEY);
            showAuthScreen();
        }

        throw new Error(message);
    }

    if (response.status === 204) return null;
    return response.json();
}

// -------------------- UI HELPERS --------------------

function toast(message) {
    const el = $("toast");
    el.textContent = message;
    el.classList.add("show");
    setTimeout(() => el.classList.remove("show"), 2800);
}

function escapeHTML(value = "") {
    return String(value).replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[char]);
}

function showAuthScreen() {
    $("auth-screen").classList.remove("hidden");
    $("app-shell").classList.add("hidden");
}


function showApplication() {
    $("auth-screen").classList.add("hidden");
    $("app-shell").classList.remove("hidden");

    $("current-user-name").textContent = currentUser.name;
    $("current-user-email").textContent = currentUser.email;

    // Only admins can invite teammates.
    $("invite-admin-panel").classList.toggle(
        "hidden",
        currentUser.role !== "admin"
    );
    loadNotifications();
}

async function handleInvitation() {
    if (!invitationToken) return false;

    try {
        const invitation = await request(
            `${API}/auth/invitation/${encodeURIComponent(invitationToken)}`
        );

        invitationEmail = invitation.email;
        invitationAccountExists = invitation.account_exists;

        $("auth-screen").classList.remove("hidden");
        $("app-shell").classList.add("hidden");

        if (invitationAccountExists) {
            $("login-panel").classList.remove("hidden");
            $("register-panel").classList.add("hidden");
            $("login-form").elements.email.value = invitationEmail;

            toast("Invitation verified. Please log in.");
        } else {
            $("register-panel").classList.remove("hidden");
            $("login-panel").classList.add("hidden");
            $("register-form").elements.email.value = invitationEmail;

            toast("Invitation verified. Create your account.");
        }

        return true;

    } catch (error) {
        showAuthScreen();
        $("login-panel").classList.remove("hidden");
        $("register-panel").classList.add("hidden");
        toast(error.message);
        return true;
    }
}

// -------------------- LOGIN / REGISTRATION --------------------

$("show-register").addEventListener("click", () => {
    $("login-panel").classList.add("hidden");
    $("register-panel").classList.remove("hidden");
});

$("show-login").addEventListener("click", () => {
    $("register-panel").classList.add("hidden");
    $("login-panel").classList.remove("hidden");
});


$("login-form").addEventListener("submit", async event => {
    event.preventDefault();

    const data = Object.fromEntries(new FormData(event.target));

    try {
        const result = await request(`${API}/auth/login`, {
            method: "POST",
            body: JSON.stringify(data)
        });

        token = result.access_token;
        localStorage.setItem(TOKEN_KEY, token);

        currentUser = await request(`${API}/auth/me`);

        // Accept invitation for an existing account.
        if (invitationToken && invitationAccountExists) {
            await request(`${API}/auth/accept-invitation`, {
                method: "POST",
                body: JSON.stringify({
                    invitation_token: invitationToken
                })
            });

            invitationToken = null;
            invitationEmail = null;
            invitationAccountExists = false;

            window.history.replaceState(
                {},
                document.title,
                window.location.pathname
            );
        }

        showApplication();
        await loadData();

        event.target.reset();
        toast(`Welcome back, ${currentUser.name}!`);

    } catch (error) {
        toast(error.message);
    }
});


$("register-form").addEventListener("submit", async event => {
    event.preventDefault();

    const data = Object.fromEntries(new FormData(event.target));

    // Check that registration is happening through an invitation.
    if (!invitationToken || invitationAccountExists) {
        toast("A valid invitation link is required to register.");
        return;
    }

    // Make sure the invited email is being used.
    if (data.email.toLowerCase() !== invitationEmail.toLowerCase()) {
        toast("Please use the email address from your invitation.");
        return;
    }

    // IMPORTANT: Send the invitation token to the backend.
    data.invitation_token = invitationToken;

    try {
        await request(`${API}/auth/register`, {
            method: "POST",
            body: JSON.stringify(data)
        });

        // Automatically log in after successful registration.
        const result = await request(`${API}/auth/login`, {
            method: "POST",
            body: JSON.stringify({
                email: data.email,
                password: data.password
            })
        });

        token = result.access_token;
        localStorage.setItem(TOKEN_KEY, token);

        currentUser = await request(`${API}/auth/me`);

        invitationToken = null;
        invitationEmail = null;
        invitationAccountExists = false;

        window.history.replaceState(
            {},
            document.title,
            window.location.pathname
        );

        showApplication();
        await loadData();

        event.target.reset();
        toast("Account created successfully!");

    } catch (error) {
        toast(error.message);
    }
});

$("logout-btn").addEventListener("click", () => {
    token = null;
    currentUser = null;

    localStorage.removeItem(TOKEN_KEY);

    projects = [];
    users = [];
    tasks = [];

    showAuthScreen();
    $("login-panel").classList.remove("hidden");
    $("register-panel").classList.add("hidden");

    toast("Logged out successfully.");
});


$("invitation-form").addEventListener("submit", async event => {
    event.preventDefault();

    const data = Object.fromEntries(new FormData(event.target));

    try {
        const result = await request(`${API}/invitations`, {
            method: "POST",
            body: JSON.stringify(data)
        });

        $("invitation-link").value = result.invitation_link;
        $("invitation-result").classList.remove("hidden");

        event.target.reset();

        toast("Invitation link generated successfully!");

    } catch (error) {
        toast(error.message);
    }
});

$("copy-invitation").addEventListener("click", async () => {
    const link = $("invitation-link").value;

    try {
        await navigator.clipboard.writeText(link);
        toast("Invitation link copied!");
    } catch (error) {
        toast("Could not copy link. Please copy it manually.");
    }
});

// -------------------- NOTIFICATIONS --------------------

async function loadNotifications() {
    if (!currentUser) return;

    try {
        const notifications = await request(
            `${API}/users/${currentUser.id}/notifications`
        );

        $("notification-count").textContent = notifications.length;
        $("notification-count").classList.toggle(
            "hidden",
            notifications.length === 0 || notificationsViewed
        );

        $("notification-list").innerHTML = notifications.length
            ? notifications.map(notification => `
                <div class="notification-item">
                    <p>${escapeHTML(notification.message)}</p>
                    <small>${escapeHTML(notification.status)}</small>
                </div>
            `).join("")
            : `<p class="muted">No notifications yet.</p>`;

    } catch (error) {
        console.error("Could not load notifications:", error);
    }
}

$("notification-btn").addEventListener("click", async () => {
    const dropdown = $("notification-dropdown");

    dropdown.classList.toggle("hidden");

    if (!dropdown.classList.contains("hidden")) {
        notificationsViewed = true;
        $("notification-count").classList.add("hidden");
        await loadNotifications();
    }
});

// -------------------- NAVIGATION --------------------

function showView(view) {
    document.querySelectorAll(".view").forEach(el =>
        el.classList.remove("active")
    );

    document.querySelectorAll(".nav-btn").forEach(el =>
        el.classList.remove("active")
    );

    $(view).classList.add("active");
    document.querySelector(`[data-view="${view}"]`)
        ?.classList.add("active");

    const titles = {
        dashboard: "Dashboard",
        projects: "Projects",
        tasks: "Tasks",
        team: "Team Members"
    };

    $("page-title").textContent = titles[view];
}

document.querySelectorAll(".nav-btn").forEach(button => {
    button.addEventListener("click", () =>
        showView(button.dataset.view)
    );
});

document.querySelectorAll("[data-goto]").forEach(button => {
    button.addEventListener("click", () =>
        showView(button.dataset.goto)
    );
});

$("quick-add").addEventListener("click", () =>
    showView("projects")
);

// -------------------- LOAD WORKSPACE DATA --------------------

async function loadData() {
    try {
        [projects, users, tasks] = await Promise.all([
            request(`${API}/projects`),
            request(`${API}/users`),
            request(`${API}/tasks`)
        ]);

        projects = await Promise.all(
            projects.map(project =>
                request(`${API}/projects/${project.id}`)
            )
        );

        renderDashboard();
        renderProjects();
        renderTasks();
        renderTeam();
        populateSelectors();

        return true;

    } catch (error) {
        console.error(error);
        toast(error.message);
        return false;
    }
}

function allTasks() {
    const result = [];

    projects.forEach(project => {
        (project.stories || []).forEach(story => {
            (story.tasks || []).forEach(task => {
                result.push({
                    ...task,
                    storyTitle: story.title,
                    projectName: project.name
                });
            });
        });
    });

    return result;
}

// -------------------- DASHBOARD --------------------

function renderDashboard() {
    const list = allTasks();

    $("stat-projects").textContent = projects.length;
    $("stat-tasks").textContent = list.length;

    $("stat-progress").textContent =
        list.filter(t => t.status === "In Progress").length;

    $("stat-done").textContent =
        list.filter(t => t.status === "Done").length;

    $("recent-projects").innerHTML = projects.length
        ? projects.slice(0, 4).map(project => {
            const count = (project.stories || []).reduce(
                (total, story) =>
                    total + (story.tasks || []).length, 0
            );

            return `
                <div class="project-card">
                    <h3>${escapeHTML(project.name)}</h3>
                    <p>${escapeHTML(project.description || "No description provided.")}</p>
                    <span class="project-meta">
                        ${count} tasks · ${escapeHTML(project.status)}
                    </span>
                </div>`;
        }).join("")
        : `<p class="muted">No projects yet. Create your first project to get started.</p>`;
}

// -------------------- PROJECTS AND STORIES --------------------

function renderProjects() {
    $("projects-list").innerHTML = projects.length
        ? projects.map(project => `
            <div class="project-card">
                <h3>${escapeHTML(project.name)}</h3>
                <p>${escapeHTML(project.description || "No description provided.")}</p>
                <span class="project-meta">
                    ${escapeHTML(project.status || "Active")}
                </span>

                ${(project.stories || []).map(story => `
                    <div class="story">
                        <h4>${escapeHTML(story.title)}</h4>
                        <p>${escapeHTML(story.description || "")}</p>
                        <p>
                            Priority: ${escapeHTML(story.priority)}
                            · Status: ${escapeHTML(story.status)}
                        </p>
                        <p>${(story.tasks || []).length} task(s)</p>
                    </div>
                `).join("")}

                <form class="story-form" data-project="${project.id}">
                    <div class="form-row">
                        <input name="title"
                               placeholder="New user story title" required>
                        <input name="description"
                               placeholder="Story description">
                        <select name="priority">
                            <option>Medium</option>
                            <option>High</option>
                            <option>Low</option>
                        </select>
                        <button class="primary-btn" type="submit">
                            Add Story
                        </button>
                    </div>
                </form>
            </div>
        `).join("")
        : `<p class="muted">No projects created yet.</p>`;
}

// -------------------- TASK BOARD --------------------

function renderTasks() {
    const list = allTasks();

    const groups = {
        "To Do": "todo-list",
        "In Progress": "progress-list",
        "Done": "done-list"
    };

    Object.entries(groups).forEach(([status, elementId]) => {
        const filtered = list.filter(task => task.status === status);

        $(elementId).innerHTML = filtered.map(task => {
            const assignee = users.find(
                user => user.id === task.assigned_to
            );

            return `
                <div class="task-card">
                    <h4>${escapeHTML(task.title)}</h4>
                    <p>
                        ${escapeHTML(task.projectName)} /
                        ${escapeHTML(task.storyTitle)}
                    </p>
                    <p>
                        <span class="priority">
                            ${escapeHTML(task.priority)}
                        </span>
                    </p>
                    <p>Assigned: ${escapeHTML(assignee?.name || "Unassigned")}</p>
                    <p>Due: ${escapeHTML(task.due_date || "Not set")}</p>

                    <select class="status-select" data-task="${task.id}">
                        ${["To Do", "In Progress", "Done"].map(value =>
                            `<option ${value === task.status ? "selected" : ""}>${value}</option>`
                        ).join("")}
                    </select>
                </div>`;
        }).join("") || `<p class="muted">No tasks here.</p>`;

        const countId = {
            "To Do": "todo-count",
            "In Progress": "progress-count",
            "Done": "done-count"
        }[status];

        $(countId).textContent = filtered.length;
    });
}

// -------------------- TEAM MEMBERS --------------------

function renderTeam() {
    $("team-list").innerHTML = users.length
        ? users.map(user => `
            <div class="team-card">
                <span class="avatar">
                    ${escapeHTML(user.name.charAt(0).toUpperCase())}
                </span>
                <div>
                    <strong>${escapeHTML(user.name)}</strong>
                    <small>${escapeHTML(user.email)}</small>
                </div>
            </div>
        `).join("")
        : `<p class="muted">No team members registered yet.</p>`;
}

function populateSelectors() {
    const storyOptions = projects.flatMap(project =>
        (project.stories || []).map(story =>
            `<option value="${story.id}">
                ${escapeHTML(project.name)} — ${escapeHTML(story.title)}
            </option>`
        )
    ).join("");

    $("task-story").innerHTML =
        `<option value="">Select user story</option>${storyOptions}`;

    $("task-assignee").innerHTML =
        `<option value="">Unassigned</option>` +
        users.map(user =>
            `<option value="${user.id}">
                ${escapeHTML(user.name)}
            </option>`
        ).join("");
}

// -------------------- CREATE PROJECT --------------------

$("project-form").addEventListener("submit", async event => {
    event.preventDefault();

    const data = Object.fromEntries(new FormData(event.target));

    try {
        await request(`${API}/projects`, {
            method: "POST",
            body: JSON.stringify(data)
        });

        event.target.reset();
        await loadData();
        toast("Project created successfully!");

    } catch (error) {
        toast(error.message);
    }
});

// -------------------- CREATE USER STORY --------------------

$("projects-list").addEventListener("submit", async event => {
    if (!event.target.matches(".story-form")) return;

    event.preventDefault();

    const projectId = event.target.dataset.project;
    const data = Object.fromEntries(new FormData(event.target));

    try {
        await request(`${API}/projects/${projectId}/stories`, {
            method: "POST",
            body: JSON.stringify(data)
        });

        await loadData();
        toast("User story created successfully!");

    } catch (error) {
        toast(error.message);
    }
});

// -------------------- CREATE TASK --------------------

$("task-form").addEventListener("submit", async event => {
    event.preventDefault();

    const form = Object.fromEntries(new FormData(event.target));
    const storyId = form.story_id;

    const data = {
        title: form.title,
        priority: form.priority,
        due_date: form.due_date || null,
        assigned_to: form.assigned_to
            ? Number(form.assigned_to)
            : null
    };

    try {
        await request(`${API}/stories/${storyId}/tasks`, {
            method: "POST",
            body: JSON.stringify(data)
        });

        event.target.reset();
        await loadData();
        toast("Task created successfully!");

    } catch (error) {
        toast(error.message);
    }
});

// -------------------- UPDATE TASK STATUS --------------------

document.querySelector(".board").addEventListener("change", async event => {
    if (!event.target.matches(".status-select")) return;

    const taskId = event.target.dataset.task;
    const status = event.target.value;

    try {
        await request(`${API}/tasks/${taskId}`, {
            method: "PUT",
            body: JSON.stringify({ status })
        });

        await loadData();
        toast("Task status updated!");

    } catch (error) {
        toast(error.message);
    }
});

// -------------------- RESTORE LOGIN SESSION --------------------

async function initializeApp() {
    // An invitation link takes priority over normal session restoration.
    if (invitationToken) {
        await handleInvitation();
        return;
    }

    // Hide account creation when there is no invitation.
    $("show-register").closest(".auth-switch")?.classList.add("hidden");

    if (!token) {
        showAuthScreen();
        return;
    }

    try {
        currentUser = await request(`${API}/auth/me`);
        showApplication();
        await loadData();

    } catch (error) {
        console.error(error);

        token = null;
        currentUser = null;
        localStorage.removeItem(TOKEN_KEY);

        showAuthScreen();
    }
}

initializeApp();
