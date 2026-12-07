
const API = "/api";

let projects = [];
let users = [];
let tasks = [];

const $ = (id) => document.getElementById(id);

async function request(url, options = {}) {
    const response = await fetch(url, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });

    if (!response.ok) {
        let message = "Something went wrong.";
        try {
            const error = await response.json();
            message = error.detail || JSON.stringify(error);
        } catch {}
        throw new Error(message);
    }

    if (response.status === 204) return null;
    return response.json();
}

function toast(message) {
    const el = $("toast");
    el.textContent = message;
    el.classList.add("show");
    setTimeout(() => el.classList.remove("show"), 2800);
}

function escapeHTML(value = "") {
    return String(value).replace(/[&<>"']/g, char => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;",
        '"': "&quot;", "'": "&#039;"
    })[char]);
}

function showView(view) {
    document.querySelectorAll(".view").forEach(el => el.classList.remove("active"));
    document.querySelectorAll(".nav-btn").forEach(el => el.classList.remove("active"));

    $(view).classList.add("active");
    document.querySelector(`[data-view="${view}"]`)?.classList.add("active");

    const titles = {
        dashboard: "Dashboard",
        projects: "Projects",
        tasks: "Tasks",
        team: "Team Members"
    };
    $("page-title").textContent = titles[view];
}

document.querySelectorAll(".nav-btn").forEach(button => {
    button.addEventListener("click", () => showView(button.dataset.view));
});

document.querySelectorAll("[data-goto]").forEach(button => {
    button.addEventListener("click", () => showView(button.dataset.goto));
});

$("quick-add").addEventListener("click", () => showView("projects"));

async function loadData() {
    try {
        [projects, users, tasks] = await Promise.all([
            request(`${API}/projects`),
            request(`${API}/users`),
            request(`${API}/tasks`)
        ]);

        // Load each project's stories and tasks.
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
    } catch (error) {
        toast(error.message);
        console.error(error);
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

function renderDashboard() {
    const list = allTasks();

    $("stat-projects").textContent = projects.length;
    $("stat-tasks").textContent = list.length;
    $("stat-progress").textContent = list.filter(t => t.status === "In Progress").length;
    $("stat-done").textContent = list.filter(t => t.status === "Done").length;

    $("recent-projects").innerHTML = projects.length
        ? projects.slice(0, 4).map(project => {
            const count = (project.stories || []).reduce(
                (total, story) => total + (story.tasks || []).length, 0
            );
            return `
                <div class="project-card">
                    <h3>${escapeHTML(project.name)}</h3>
                    <p>${escapeHTML(project.description || "No description provided.")}</p>
                    <span class="project-meta">${count} tasks · ${escapeHTML(project.status)}</span>
                </div>`;
        }).join("")
        : `<p class="muted">No projects yet. Create your first project to get started.</p>`;
}

function renderProjects() {
    $("projects-list").innerHTML = projects.length
        ? projects.map(project => `
            <div class="project-card">
                <h3>${escapeHTML(project.name)}</h3>
                <p>${escapeHTML(project.description || "No description provided.")}</p>
                <span class="project-meta">${escapeHTML(project.status || "Active")}</span>
                ${(project.stories || []).map(story => `
                    <div class="story">
                        <h4>${escapeHTML(story.title)}</h4>
                        <p>${escapeHTML(story.description || "")}</p>
                        <p>Priority: ${escapeHTML(story.priority)} · Status: ${escapeHTML(story.status)}</p>
                        <p>${(story.tasks || []).length} task(s)</p>
                    </div>
                `).join("")}
                <form class="story-form" data-project="${project.id}">
                    <div class="form-row">
                        <input name="title" placeholder="New user story title" required>
                        <input name="description" placeholder="Story description">
                        <select name="priority">
                            <option>Medium</option><option>High</option><option>Low</option>
                        </select>
                        <button class="primary-btn" type="submit">Add Story</button>
                    </div>
                </form>
            </div>
        `).join("")
        : `<p class="muted">No projects created yet.</p>`;
}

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
            const assignee = users.find(user => user.id === task.assigned_to);
            return `
                <div class="task-card">
                    <h4>${escapeHTML(task.title)}</h4>
                    <p>${escapeHTML(task.projectName)} / ${escapeHTML(task.storyTitle)}</p>
                    <p><span class="priority">${escapeHTML(task.priority)}</span></p>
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

function renderTeam() {
    $("team-list").innerHTML = users.length
        ? users.map(user => `
            <div class="team-card">
                <span class="avatar">${escapeHTML(user.name.charAt(0).toUpperCase())}</span>
                <div>
                    <strong>${escapeHTML(user.name)}</strong>
                    <small>${escapeHTML(user.email)}</small>
                </div>
            </div>
        `).join("")
        : `<p class="muted">No team members added yet.</p>`;
}

function populateSelectors() {
    const storyOptions = projects.flatMap(project =>
        (project.stories || []).map(story =>
            `<option value="${story.id}">${escapeHTML(project.name)} — ${escapeHTML(story.title)}</option>`
        )
    ).join("");

    $("task-story").innerHTML =
        `<option value="">Select user story</option>${storyOptions}`;

    $("task-assignee").innerHTML =
        `<option value="">Unassigned</option>` +
        users.map(user =>
            `<option value="${user.id}">${escapeHTML(user.name)}</option>`
        ).join("");
}

// Create project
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

// Create user story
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

// Create task
$("task-form").addEventListener("submit", async event => {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.target));
    const storyId = form.story_id;

    const data = {
        title: form.title,
        priority: form.priority,
        due_date: form.due_date || null,
        assigned_to: form.assigned_to ? Number(form.assigned_to) : null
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

// Create team member
$("user-form").addEventListener("submit", async event => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.target));

    try {
        await request(`${API}/users`, {
            method: "POST",
            body: JSON.stringify(data)
        });
        event.target.reset();
        await loadData();
        toast("Team member added successfully!");
    } catch (error) {
        toast(error.message);
    }
});

// Update task status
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

loadData();
