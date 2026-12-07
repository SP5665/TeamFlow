import logging
import time
import os
import jwt
import secrets
import hashlib

from datetime import datetime, timedelta, timezone

from fastapi import (
    FastAPI, Depends, HTTPException, BackgroundTasks, Request
)
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import inspect, text

from pwdlib import PasswordHash

from app.database import Base, engine, get_db, SessionLocal
from app.models import (
    User, Project, ProjectMember, UserStory, Task, Notification,
    TeamInvitation
)
from app.schemas import (
    UserCreate, UserOut,
    RegisterRequest, LoginRequest, TokenResponse, PasswordChange,
    InvitationCreate,
    ProjectCreate, ProjectOut,
    ProjectMemberCreate, ProjectMemberOut,
    StoryCreate, StoryOut,
    TaskCreate, TaskUpdate, TaskOut,
    NotificationOut
)
from fastapi.openapi.utils import get_openapi

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="TeamFlow API",
    description="Agile Project Management Tool for Small Teams",
    version="1.0.0"
)

VALID_STATUSES = ["To Do", "In Progress", "Done"]
VALID_PRIORITIES = ["Low", "Medium", "High"]

# Initialize database
Base.metadata.create_all(bind=engine)

# Add new columns to existing users table without deleting data.
with engine.begin() as connection:
    columns = [
        column["name"]
        for column in inspect(engine).get_columns("users")
    ]

    if "hashed_password" not in columns:
        connection.execute(
            text("ALTER TABLE users ADD COLUMN hashed_password VARCHAR(255)")
        )

    if "role" not in columns:
        connection.execute(
            text("ALTER TABLE users ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'member'")
        )

# Initialize password hashing.
password_hasher = PasswordHash.recommended()

# Give existing accounts a temporary password if they don't have one.
# The first existing user becomes the workspace administrator.
with SessionLocal() as db:
    existing_users = db.query(User).order_by(User.id).all()

    for index, user in enumerate(existing_users):
        if not user.hashed_password:
            user.hashed_password = password_hasher.hash("TeamFlow@123")

        if index == 0:
            user.role = "admin"

    db.commit()

# Development secret. Set TEAMFLOW_SECRET_KEY in the environment
# before deploying the application.
SECRET_KEY = os.getenv(
    "TEAMFLOW_SECRET_KEY",
    "development-only-change-this-secret-before-deployment"
)
ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 60 * 8

# ==========================================
# AUTHENTICATION
# ==========================================

security = HTTPBearer(auto_error=False)


def create_access_token(user_id: int):
    expires = datetime.now(timezone.utc) + timedelta(
        minutes=TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "exp": expires
    }

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    if credentials is None:
        raise HTTPException(401, "Please log in first")

    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, KeyError):
        raise HTTPException(401, "Invalid or expired login token")

    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(401, "User account not found")

    return user


@app.middleware("http")
async def require_api_authentication(request: Request, call_next):
    path = request.url.path

    public_paths = {
        "/api/auth/register",
        "/api/auth/login"
    }

    # Allow invitation validation without login.
    is_public_invitation = path.startswith(
        "/api/auth/invitation/"
    )

    if path.startswith("/api/") and (
        path not in public_paths and not is_public_invitation
    ):
        authorization = request.headers.get("Authorization")

        if not authorization or not authorization.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"detail": "Please log in first"}
            )

        token = authorization.split(" ", 1)[1]

        try:
            payload = jwt.decode(
                token,
                SECRET_KEY,
                algorithms=[ALGORITHM]
            )
            user_id = int(payload["sub"])

        except (jwt.InvalidTokenError, ValueError, KeyError):
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or expired login token"}
            )

        with SessionLocal() as db:
            user = db.query(User).filter(User.id == user_id).first()

            if not user:
                return JSONResponse(
                    status_code=401,
                    content={"detail": "User account not found"}
                )

    return await call_next(request)

def require_admin(user: User):
    if user.role != "admin":
        raise HTTPException(403, "Administrator permission required")


# ==========================================
# TEAM INVITATIONS
# ==========================================

@app.post("/api/invitations", status_code=201)
def create_invitation(
    data: InvitationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    require_admin(current_user)

    email = str(data.email).strip().lower()

    # Expire any previous unused invitations for this email.
    now = datetime.now(timezone.utc)

    previous_invitations = db.query(TeamInvitation).filter(
        TeamInvitation.email == email,
        TeamInvitation.used_at.is_(None)
    ).all()

    for invitation in previous_invitations:
        invitation.expires_at = now

    # Generate a secure, unpredictable invitation token.
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

    invitation = TeamInvitation(
        email=email,
        token_hash=token_hash,
        expires_at=now + timedelta(hours=24),
        created_by=current_user.id
    )

    db.add(invitation)
    db.commit()

    invitation_link = (
        f"{str(request.base_url).rstrip('/')}/?token={raw_token}"
    )

    return {
        "message": "Invitation created successfully",
        "email": email,
        "invitation_link": invitation_link,
        "expires_in_hours": 24
    }


@app.get("/api/auth/invitation/{token}")
def validate_invitation(
    token: str,
    db: Session = Depends(get_db)
):
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    invitation = db.query(TeamInvitation).filter(
        TeamInvitation.token_hash == token_hash
    ).first()

    if not invitation:
        raise HTTPException(404, "Invalid invitation link")

    if invitation.used_at is not None:
        raise HTTPException(400, "This invitation has already been used")

    expiry = invitation.expires_at

    # SQLite may return a naive datetime even when timezone=True.
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry <= datetime.now(timezone.utc):
        raise HTTPException(400, "This invitation has expired")

    existing_user = db.query(User).filter(
        User.email == invitation.email
    ).first()

    return {
        "valid": True,
        "email": invitation.email,
        "account_exists": existing_user is not None
    }

@app.post("/api/auth/accept-invitation")
def accept_invitation(
    data: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    invitation_token = data.get("invitation_token", "")

    token_hash = hashlib.sha256(
        invitation_token.encode()
    ).hexdigest()

    invitation = db.query(TeamInvitation).filter(
        TeamInvitation.token_hash == token_hash
    ).first()

    if not invitation:
        raise HTTPException(400, "Invalid invitation")

    if invitation.used_at is not None:
        raise HTTPException(400, "This invitation has already been used")

    expiry = invitation.expires_at

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry <= datetime.now(timezone.utc):
        raise HTTPException(400, "This invitation has expired")

    if invitation.email.lower() != current_user.email.lower():
        raise HTTPException(
            403,
            "This invitation belongs to a different email address"
        )

    invitation.used_at = datetime.now(timezone.utc)
    db.commit()

    return {"message": "Invitation accepted successfully"}

@app.post("/api/auth/register", response_model=UserOut, status_code=201)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    email = str(data.email).strip().lower()

    if len(data.password) < 8:
        raise HTTPException(
            400,
            "Password must contain at least 8 characters"
        )

    existing = db.query(User).filter(
        User.email == email
    ).first()

    if existing:
        raise HTTPException(400, "Email already registered")

    token_hash = hashlib.sha256(
        data.invitation_token.encode()
    ).hexdigest()

    invitation = db.query(TeamInvitation).filter(
        TeamInvitation.token_hash == token_hash
    ).first()

    if not invitation:
        raise HTTPException(400, "Invalid invitation")

    if invitation.used_at is not None:
        raise HTTPException(400, "This invitation has already been used")

    expiry = invitation.expires_at

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry <= datetime.now(timezone.utc):
        raise HTTPException(400, "This invitation has expired")

    if invitation.email.lower() != email:
        raise HTTPException(
            403,
            "This invitation was issued to a different email address"
        )

    user = User(
        name=data.name,
        email=email,
        hashed_password=password_hasher.hash(data.password),
        role="member"
    )

    db.add(user)

    # Mark the invitation as used.
    invitation.used_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(user)

    return user

@app.post("/api/auth/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(
        User.email == data.email
    ).first()

    if not user or not user.hashed_password:
        raise HTTPException(401, "Incorrect email or password")

    if not password_hasher.verify(data.password, user.hashed_password):
        raise HTTPException(401, "Incorrect email or password")

    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user
    }


@app.get("/api/auth/me", response_model=UserOut)
def get_my_account(user: User = Depends(get_current_user)):
    return user


@app.post("/api/auth/change-password")
def change_password(
    data: PasswordChange,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not password_hasher.verify(
        data.current_password,
        user.hashed_password
    ):
        raise HTTPException(400, "Current password is incorrect")

    if len(data.new_password) < 8:
        raise HTTPException(400, "New password must contain at least 8 characters")

    user.hashed_password = password_hasher.hash(data.new_password)
    db.commit()

    return {"message": "Password changed successfully"}


# ==========================================
# PROJECT MEMBERSHIP
# ==========================================

@app.post(
    "/api/projects/{project_id}/members",
    response_model=ProjectMemberOut,
    status_code=201
)
def add_project_member(
    project_id: int,
    data: ProjectMemberCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    require_admin(current_user)

    project = db.query(Project).filter(
        Project.id == project_id
    ).first()

    if not project:
        raise HTTPException(404, "Project not found")

    member = db.query(User).filter(
        User.id == data.user_id
    ).first()

    if not member:
        raise HTTPException(404, "User not found")

    if data.role not in ["admin", "member"]:
        raise HTTPException(400, "Role must be admin or member")

    existing = db.query(ProjectMember).filter_by(
        project_id=project_id,
        user_id=data.user_id
    ).first()

    if existing:
        raise HTTPException(400, "User is already a project member")

    project_member = ProjectMember(
        project_id=project_id,
        user_id=data.user_id,
        role=data.role
    )

    db.add(project_member)
    db.commit()
    db.refresh(project_member)

    return project_member


@app.get("/api/projects/{project_id}/members")
def get_project_members(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    memberships = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id
    ).all()

    return [
        {
            "id": membership.id,
            "user_id": membership.user.id,
            "name": membership.user.name,
            "email": membership.user.email,
            "role": membership.role
        }
        for membership in memberships
    ]

# ==========================================
# BACKGROUND NOTIFICATION WORKFLOW
# ==========================================

def create_notification(user_id: int, task_title: str):
    """Create an in-app notification with retry handling."""

    for attempt in range(1, 4):
        db = SessionLocal()

        try:
            notification = Notification(
                user_id=user_id,
                message=f"You have been assigned a new task: {task_title}",
                status="Delivered",
                attempts=attempt
            )

            db.add(notification)
            db.commit()

            logger.info("Notification created for user %s", user_id)
            return

        except SQLAlchemyError:
            db.rollback()
            logger.exception("Notification attempt %s failed", attempt)

            if attempt < 3:
                time.sleep(attempt)

        finally:
            db.close()

    logger.error("Notification failed after 3 attempts")


# ==========================================
# HOME
# ==========================================

@app.get("/", include_in_schema=False)
def home():
    return FileResponse("static/index.html")


# ==========================================
# USERS
# ==========================================

@app.get("/api/users", response_model=list[UserOut])
def get_users(db: Session = Depends(get_db)):
    return db.query(User).all()


# ==========================================
# PROJECTS
# ==========================================

@app.post("/api/projects", response_model=ProjectOut, status_code=201)
def create_project(data: ProjectCreate, db: Session = Depends(get_db)):

    project = Project(**data.model_dump())

    db.add(project)
    db.commit()
    db.refresh(project)

    return project


@app.get("/api/projects", response_model=list[ProjectOut])
def get_projects(db: Session = Depends(get_db)):
    return db.query(Project).all()


@app.get("/api/projects/{project_id}")
def get_project(project_id: int, db: Session = Depends(get_db)):

    project = db.query(Project).filter(
        Project.id == project_id
    ).first()

    if not project:
        raise HTTPException(404, "Project not found")

    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "status": project.status,
        "stories": [
            {
                "id": story.id,
                "title": story.title,
                "description": story.description,
                "priority": story.priority,
                "status": story.status,
                "tasks": [
                    {
                        "id": task.id,
                        "title": task.title,
                        "description": task.description,
                        "status": task.status,
                        "priority": task.priority,
                        "due_date": task.due_date,
                        "assigned_to": task.assigned_to,
                        "assignee": (
                            task.assignee.name if task.assignee else None
                        )
                    }
                    for task in story.tasks
                ]
            }
            for story in project.stories
        ]
    }


@app.put("/api/projects/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    data: ProjectCreate,
    db: Session = Depends(get_db)
):

    project = db.query(Project).filter(
        Project.id == project_id
    ).first()

    if not project:
        raise HTTPException(404, "Project not found")

    project.name = data.name
    project.description = data.description

    db.commit()
    db.refresh(project)

    return project


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db)):

    project = db.query(Project).filter(
        Project.id == project_id
    ).first()

    if not project:
        raise HTTPException(404, "Project not found")

    db.delete(project)
    db.commit()

    return {"message": "Project deleted successfully"}


# ==========================================
# USER STORIES
# ==========================================

@app.post(
    "/api/projects/{project_id}/stories",
    response_model=StoryOut,
    status_code=201
)
def create_story(
    project_id: int,
    data: StoryCreate,
    db: Session = Depends(get_db)
):

    project = db.query(Project).filter(
        Project.id == project_id
    ).first()

    if not project:
        raise HTTPException(404, "Project not found")

    if data.priority not in VALID_PRIORITIES:
        raise HTTPException(400, "Invalid priority")

    story = UserStory(
        **data.model_dump(),
        project_id=project_id
    )

    db.add(story)
    db.commit()
    db.refresh(story)

    return story


@app.put("/api/stories/{story_id}", response_model=StoryOut)
def update_story(
    story_id: int,
    data: StoryCreate,
    db: Session = Depends(get_db)
):

    story = db.query(UserStory).filter(
        UserStory.id == story_id
    ).first()

    if not story:
        raise HTTPException(404, "Story not found")

    if data.priority not in VALID_PRIORITIES:
        raise HTTPException(400, "Invalid priority")

    story.title = data.title
    story.description = data.description
    story.priority = data.priority

    db.commit()
    db.refresh(story)

    return story


@app.delete("/api/stories/{story_id}")
def delete_story(story_id: int, db: Session = Depends(get_db)):

    story = db.query(UserStory).filter(
        UserStory.id == story_id
    ).first()

    if not story:
        raise HTTPException(404, "Story not found")

    db.delete(story)
    db.commit()

    return {"message": "Story deleted successfully"}


# ==========================================
# TASKS
# ==========================================

@app.post(
    "/api/stories/{story_id}/tasks",
    response_model=TaskOut,
    status_code=201
)
def create_task(
    story_id: int,
    data: TaskCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):

    story = db.query(UserStory).filter(
        UserStory.id == story_id
    ).first()

    if not story:
        raise HTTPException(404, "Story not found")

    if data.priority not in VALID_PRIORITIES:
        raise HTTPException(400, "Invalid priority")

    if data.assigned_to is not None:
        user = db.query(User).filter(
            User.id == data.assigned_to
        ).first()

        if not user:
            raise HTTPException(404, "User not found")

    task = Task(
        **data.model_dump(),
        story_id=story_id
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    if task.assigned_to is not None:
        background_tasks.add_task(
            create_notification,
            task.assigned_to,
            task.title
        )

    return task


@app.get("/api/tasks", response_model=list[TaskOut])
def get_tasks(db: Session = Depends(get_db)):
    return db.query(Task).all()


@app.put("/api/tasks/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    data: TaskUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):

    task = db.query(Task).filter(
        Task.id == task_id
    ).first()

    if not task:
        raise HTTPException(404, "Task not found")

    updates = data.model_dump(exclude_unset=True)
    old_assignee = task.assigned_to

    if "status" in updates and updates["status"] not in VALID_STATUSES:
        raise HTTPException(400, "Invalid task status")

    if "priority" in updates and updates["priority"] not in VALID_PRIORITIES:
        raise HTTPException(400, "Invalid priority")

    new_assignee = updates.get("assigned_to", old_assignee)

    if new_assignee is not None and new_assignee != old_assignee:
        user = db.query(User).filter(
            User.id == new_assignee
        ).first()

        if not user:
            raise HTTPException(404, "User not found")

    for key, value in updates.items():
        setattr(task, key, value)

    db.commit()
    db.refresh(task)

    if new_assignee is not None and new_assignee != old_assignee:
        background_tasks.add_task(
            create_notification,
            new_assignee,
            task.title
        )

    return task


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db)):

    task = db.query(Task).filter(
        Task.id == task_id
    ).first()

    if not task:
        raise HTTPException(404, "Task not found")

    db.delete(task)
    db.commit()

    return {"message": "Task deleted successfully"}


# ==========================================
# NOTIFICATIONS
# ==========================================

@app.get(
    "/api/users/{user_id}/notifications",
    response_model=list[NotificationOut]
)
def get_notifications(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if user_id != current_user.id:
        raise HTTPException(
            403,
            "You can only view your own notifications"
        )

    return db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).order_by(Notification.id.desc()).all()


# ==========================================
# DASHBOARD
# ==========================================

@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db)):

    return {
        "total_projects": db.query(Project).count(),
        "total_stories": db.query(UserStory).count(),
        "total_tasks": db.query(Task).count(),

        "completed_tasks": db.query(Task).filter(
            Task.status == "Done"
        ).count(),

        "pending_tasks": db.query(Task).filter(
            Task.status == "To Do"
        ).count(),

        "in_progress_tasks": db.query(Task).filter(
            Task.status == "In Progress"
        ).count()
    }


# ==========================================
# FRONTEND STATIC FILES
# ==========================================

app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static"
)

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    for path, methods in openapi_schema["paths"].items():
        if (
            path.startswith("/api/")
            and path not in {
                "/api/auth/register",
                "/api/auth/login"
            }
            and not path.startswith("/api/auth/invitation/")
        ):
            for operation in methods.values():
                if isinstance(operation, dict) and "responses" in operation:
                    operation["security"] = [{"HTTPBearer": []}]

    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi

@app.get("/api/notifications")
def get_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).order_by(
        Notification.created_at.desc()
    ).all()