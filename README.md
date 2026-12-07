# TeamFlow – Agile Project Management Tool

A full-stack Agile project management application designed for small teams to organize projects, break work into user stories and tasks, assign responsibilities, and track progress through a simple workflow.

## Live Application

- **Live Demo:** `https://teamflow-lfvi.onrender.com/`
- **GitHub Repository:** https://github.com/SP5665/TeamFlow
- **API Documentation:** `https://teamflow-lfvi.onrender.com/docs`

> The application may take a short time to respond after inactivity because it uses Render's free web service tier.

---

## 1. Project Overview

TeamFlow provides a centralized workspace for small teams to plan and manage their work using an Agile-inspired hierarchy.

The application follows this structure:

```text
Project
  └── User Stories
        └── Tasks
              └── Assigned Team Member
```

A project can contain multiple user stories, and each user story can contain multiple tasks. Tasks can be assigned to team members, given priorities and due dates, and updated as work progresses.

The application also provides a dashboard for tracking overall project activity and an in-app notification workflow for task assignments.

## 2. Features

### Project and Work Management
- Create, view, update, and delete projects.
- Organize projects into user stories.
- Create and manage tasks under individual user stories.
- Set task priorities and due dates.
- Assign tasks to team members.
- Track task progress using To Do, In Progress, and Done statuses.
- View project details along with their associated stories and tasks.

### Authentication and Team Management
- Secure login using JWT-based authentication.
- Password hashing using `pwdlib`.
- Admin and team-member roles.
- Invitation-based team registration.
- Time-limited invitations with single-use validation.
- Password change functionality.
- Project-level team membership records.

### Dashboard and Notifications
- View total projects, stories, and tasks.
- Track completed, pending, and in-progress tasks.
- Generate in-app notifications when tasks are assigned.
- Retry notification creation when database operations fail.

## 3. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, JavaScript |
| Backend | Python, FastAPI |
| ORM | SQLAlchemy |
| Database (local) | SQLite |
| Database (deployment) | PostgreSQL (Neon) |
| Authentication | JWT |
| Password Hashing | pwdlib |
| API Documentation | FastAPI / OpenAPI / Swagger UI |
| Deployment | Render |
| Version Control | Git and GitHub |

## 4. Application Architecture

TeamFlow follows a simple layered architecture.

```text
             User / Browser
                   |
                   v
          HTML, CSS and JavaScript
                   |
                   v
              FastAPI
                   |
          -------------------
          |        |        |
       Auth     Business   Background
       Logic     Logic      Tasks
          |        |        |
          -------------------
                   |
                   v
              SQLAlchemy
                   |
                   v
           SQLite / PostgreSQL
```

### Main Backend Components

| File | Responsibility |
|---|---|
| `app/main.py` | Application initialization, API routes, authentication, and background notifications |
| `app/models.py` | SQLAlchemy database models and relationships |
| `app/schemas.py` | Pydantic request and response validation |
| `app/database.py` | Database engine, session management, and connection configuration |
| `static/` | Frontend HTML, CSS, and JavaScript |
| `requirements.txt` | Python dependencies |

### Request Flow

1. The user interacts with the frontend.
2. JavaScript sends HTTP requests to FastAPI endpoints.
3. FastAPI validates incoming data using Pydantic schemas.
4. SQLAlchemy performs database operations.
5. The API returns structured JSON responses.
6. When a task is assigned, a background notification workflow is triggered.

## 5. Database Design

The database uses a relational model with foreign-key relationships.

### Entity Relationships

```text
Users
  |
  | 1:N
  v
Tasks (assigned_to)

Projects
  |
  | 1:N
  v
User Stories
  |
  | 1:N
  v
Tasks

Projects
  |
  | 1:N
  v
Project Members
  |
  | N:1
  v
Users

Users
  |
  | 1:N
  v
Notifications

Users
  |
  | 1:N
  v
Team Invitations (created_by)
```

### Database Tables

**1. users**

Stores registered team members and their authentication information.

| Column | Description |
|---|---|
| id | Primary key |
| name | User's name |
| email | Unique email address |
| hashed_password | Hashed password |
| role | Admin or member |

**2. projects**

Stores project information.

| Column | Description |
|---|---|
| id | Primary key |
| name | Project name |
| description | Project description |
| status | Project status |

**3. user_stories**

Stores user stories belonging to projects.

| Column | Description |
|---|---|
| id | Primary key |
| title | Story title |
| description | Story description |
| priority | Story priority |
| status | Story status |
| project_id | Foreign key referencing projects |

**4. tasks**

Stores individual work items belonging to user stories.

| Column | Description |
|---|---|
| id | Primary key |
| title | Task title |
| description | Task description |
| status | Task status |
| priority | Task priority |
| due_date | Task due date |
| story_id | Foreign key referencing user_stories |
| assigned_to | Foreign key referencing users |

**5. project_members**

Maintains project membership information.

| Column | Description |
|---|---|
| id | Primary key |
| project_id | Foreign key referencing projects |
| user_id | Foreign key referencing users |
| role | Project membership role |

A unique constraint prevents the same user from being added to a project more than once.

**6. notifications**

Stores in-app task assignment notifications.

| Column | Description |
|---|---|
| id | Primary key |
| message | Notification message |
| status | Notification status |
| attempts | Number of processing attempts |
| created_at | Creation timestamp |
| user_id | Foreign key referencing users |

**7. team_invitations**

Stores invitation information for controlled team registration.

| Column | Description |
|---|---|
| id | Primary key |
| email | Invited email address |
| token_hash | Hashed invitation token |
| expires_at | Invitation expiry |
| used_at | Timestamp when invitation is used |
| created_at | Creation timestamp |
| created_by | User who created the invitation |

### Relationship Design

- One project can contain multiple user stories.
- One user story belongs to one project.
- One user story can contain multiple tasks.
- Each task belongs to one user story.
- A task can optionally be assigned to a user.
- Projects and users are connected through the project_members table.
- Users can have multiple notifications.

The hierarchy is represented using foreign keys, allowing related work items to be retrieved and managed through their parent records.

## 6. API Documentation

Interactive API documentation is generated automatically by FastAPI using OpenAPI.

Once the application is running, access:

- Swagger UI: `https://teamflow-lfvi.onrender.com/docs`
- ReDoc: `https://teamflow-lfvi.onrender.com/redoc`

### Authentication APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/login` | Authenticate a user |
| POST | `/api/auth/register` | Register using an invitation |
| GET | `/api/auth/me` | Retrieve current user |
| POST | `/api/auth/change-password` | Change password |
| GET | `/api/auth/invitation/{token}` | Validate an invitation |
| POST | `/api/auth/accept-invitation` | Accept an invitation |
| POST | `/api/invitations` | Create a team invitation |

### User and Membership APIs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/users` | Retrieve users |
| POST | `/api/projects/{project_id}/members` | Add a project member |
| GET | `/api/projects/{project_id}/members` | Retrieve project members |

### Project APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/projects` | Create a project |
| GET | `/api/projects` | Retrieve all projects |
| GET | `/api/projects/{project_id}` | Retrieve project details and hierarchy |
| PUT | `/api/projects/{project_id}` | Update a project |
| DELETE | `/api/projects/{project_id}` | Delete a project |

### User Story APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/projects/{project_id}/stories` | Create a user story |
| PUT | `/api/stories/{story_id}` | Update a user story |
| DELETE | `/api/stories/{story_id}` | Delete a user story |

### Task APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/stories/{story_id}/tasks` | Create a task |
| GET | `/api/tasks` | Retrieve tasks |
| PUT | `/api/tasks/{task_id}` | Update a task |
| DELETE | `/api/tasks/{task_id}` | Delete a task |

### Dashboard and Notification APIs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/dashboard` | Retrieve dashboard statistics |
| GET | `/api/users/{user_id}/notifications` | Retrieve user notifications |

Most API routes require a valid bearer token. Login, registration, and invitation validation are exceptions. The invitation creation and project-member addition operations additionally require administrator privileges.

## 7. Asynchronous Workflow: Task Assignment Notifications

TeamFlow implements a background notification workflow using FastAPI's `BackgroundTasks`.

### Workflow

1. A user creates a task or updates an existing task with a new assignee.
2. The task is first saved to the database.
3. A background notification task is scheduled for the assigned user.
4. The notification is stored in the notifications table.
5. The assigned user can retrieve their notifications through the notification API.

### Failure Handling

- Notification creation uses a separate database session.
- Database errors trigger a rollback.
- Failed operations are retried up to three times.
- A short delay is introduced between retry attempts.
- Failures are recorded in application logs.

### Design Trade-off

FastAPI BackgroundTasks was chosen because the application targets a small team and the workflow is relatively lightweight. It avoids introducing additional infrastructure such as Redis and a separate worker service.

The current implementation runs within the application process. Therefore, pending background work is not guaranteed to survive an application crash or restart. A durable task queue with persistent job storage would be a suitable improvement for a larger deployment.

## 8. Local Setup Instructions

### Prerequisites

- Python 3.11 or later
- Git
- A code editor such as VS Code

### Step 1: Clone the Repository

```bash
git clone https://github.com/SP5665/TeamFlow.git
cd TeamFlow
```

### Step 2: Create a Virtual Environment

**Windows PowerShell:**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

For local development, TeamFlow uses SQLite by default. No database URL is required.

For PostgreSQL, configure:

```powershell
$env:DATABASE_URL = "YOUR_POSTGRESQL_CONNECTION_STRING"
$env:TEAMFLOW_SECRET_KEY = "YOUR_SECURE_SECRET_KEY"
```

Do not commit database credentials or secret keys to GitHub.

### Step 5: Run the Application

```bash
uvicorn app.main:app --reload
```

Open the application at:

`http://localhost:8000`

API documentation:

`http://localhost:8000/docs`

The database tables are initialized by the application when it starts.

## 9. Deployment

The application is deployed using Render for hosting and Neon PostgreSQL for cloud database persistence.

### Deployment Configuration

| Component | Service |
|---|---|
| Application hosting | Render |
| Cloud database | Neon PostgreSQL |
| Source code | GitHub |

### Render Configuration

**Build command:**

```bash
pip install -r requirements.txt
```

**Start command:**

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

### Environment Variables

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `TEAMFLOW_SECRET_KEY` | Secret used for JWT signing |

The application uses SQLite by default when `DATABASE_URL` is not configured. In deployment, the PostgreSQL connection string is supplied through Render environment variables.

## 10. Design Decisions and Trade-offs

**1. SQLAlchemy ORM**

SQLAlchemy was selected to represent database entities and relationships using Python models. It simplifies database operations and supports both SQLite and PostgreSQL through the same application layer.

**2. SQLite for Local Development**

SQLite provides a lightweight setup without requiring a separate database server. PostgreSQL is used for the deployed environment to provide persistent cloud storage.

**3. JWT Authentication**

JWT provides stateless authentication for API requests. Tokens are signed using HS256 and have a configured expiry period.

**4. Invitation-Based Registration**

Registration requires a valid invitation associated with the user's email address. Invitation tokens are stored as hashes, expire after 24 hours, and can only be used once.

**5. FastAPI BackgroundTasks**

A lightweight background mechanism was preferred over a separate queue system to keep deployment and maintenance simple for a small-team application.

**6. Relational Hierarchy**

Foreign keys model the Project → User Story → Task structure explicitly. This maintains clear parent-child relationships and supports retrieving structured project information.

## 11. Security Considerations

The application incorporates the following security measures:

- Passwords are stored as hashes rather than plaintext.
- JWT tokens are signed and validated before protected API access.
- Passwords must meet a minimum length requirement during registration and password changes.
- Invitation tokens are stored as SHA-256 hashes rather than raw tokens.
- Invitations expire and are marked as used after successful registration.
- Administrator-only checks are applied to invitation creation and project-member addition.
- Sensitive deployment configuration is supplied through environment variables.

### Current Limitations

The application is an assignment-scale implementation and would require additional hardening before production use with sensitive organizational data.

Potential improvements include more comprehensive resource-level authorization, stricter access checks for user-specific data, rate limiting on authentication endpoints, stronger input validation, and structured security auditing.

## 12. AI Usage

AI tools were used as development assistance during the project for tasks such as understanding implementation approaches, troubleshooting errors, refining code, and improving documentation.

Design choices, implementation, integration, testing, and evaluation of the application were carried out as part of the development process. AI-generated suggestions were reviewed and adapted to the project's requirements.

## 13. Future Improvements

With additional development time, the application could be extended with:

- More granular role-based and project-level permissions.
- Improved task filtering, sorting, and search.
- Sprint planning and Kanban board views.
- Task comments and activity history.
- Due-date reminders and overdue notifications.
- A durable background job queue with persistent retries.
- Automated unit and integration testing.
- Database migrations using Alembic.
- Pagination and filtering for larger datasets.
- Improved monitoring, logging, and deployment automation.

## 14. Conclusion

TeamFlow demonstrates a full-stack Agile project management workflow for small teams, with a relational data model, REST APIs, authentication, persistent storage, and a background notification mechanism.

The application focuses on maintaining a clear work hierarchy, simplifying team coordination, and providing a practical foundation that can be extended with more advanced project management capabilities.

---

**Repository:** https://github.com/SP5665/TeamFlow

**Built with Python, FastAPI, SQLAlchemy, HTML, CSS, and JavaScript.**