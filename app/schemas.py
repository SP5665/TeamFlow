
from pydantic import BaseModel, ConfigDict, EmailStr
from typing import Optional


class UserCreate(BaseModel):
    name: str
    email: EmailStr

class RegisterRequest(UserCreate):
    password: str
    invitation_token: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str
    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None


class ProjectOut(ProjectCreate):
    id: int
    status: str
    model_config = ConfigDict(from_attributes=True)


class ProjectMemberCreate(BaseModel):
    user_id: int
    role: str = "member"


class ProjectMemberOut(BaseModel):
    id: int
    project_id: int
    user_id: int
    role: str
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

class InvitationCreate(BaseModel):
    email: EmailStr