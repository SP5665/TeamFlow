
import logging
import time

from fastapi import (
    FastAPI, Depends, HTTPException, BackgroundTasks
)
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.database import Base, engine, get_db, SessionLocal
from app.models import User, Project, UserStory, Task, Notification
from app.schemas import (
    UserCreate, UserOut,
    ProjectCreate, ProjectOut,
    StoryCreate, StoryOut,
    TaskCreate, TaskUpdate, TaskOut,
    NotificationOut
)
from fastapi.responses import FileResponse

# Initialize database
Base.metadata.create_all(bind=engine)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="TeamFlow API",
    description="Agile Project Management Tool for Small Teams",
    version="1.0.0"
)

VALID_STATUSES = ["To Do", "In Progress", "Done"]
VALID_PRIORITIES = ["Low", "Medium", "High"]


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

@app.post("/api/users", response_model=UserOut, status_code=201)
def create_user(data: UserCreate, db: Session = Depends(get_db)):

    existing = db.query(User).filter(
        User.email == data.email
    ).first()

    if existing:
        raise HTTPException(400, "Email already registered")

    user = User(**data.model_dump())
    db.add(user)
    db.commit()
    db.refresh(user)

    return user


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
def get_notifications(user_id: int, db: Session = Depends(get_db)):

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if not user:
        raise HTTPException(404, "User not found")

    return db.query(Notification).filter(
        Notification.user_id == user_id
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
