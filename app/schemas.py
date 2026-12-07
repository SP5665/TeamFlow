
from pydantic import BaseModel, ConfigDict
from typing import Optional


class UserCreate(BaseModel):
    name: str
    email: str


class UserOut(UserCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None


class ProjectOut(ProjectCreate):
    id: int
    status: str
    model_config = ConfigDict(from_attributes=True)


class StoryCreate(BaseModel):
    title: str
    description: Optional[str] = None
    priority: str = "Medium"


class StoryOut(StoryCreate):
    id: int
    status: str
    project_id: int
    model_config = ConfigDict(from_attributes=True)


class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    priority: str = "Medium"
    due_date: Optional[str] = None
    assigned_to: Optional[int] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    due_date: Optional[str] = None
    assigned_to: Optional[int] = None


class TaskOut(TaskCreate):
    id: int
    status: str
    story_id: int
    model_config = ConfigDict(from_attributes=True)


class NotificationOut(BaseModel):
    id: int
    message: str
    status: str
    attempts: int
    model_config = ConfigDict(from_attributes=True)
