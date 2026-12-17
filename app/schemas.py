
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TicketCreate(BaseModel):
    category_id: int
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=10)


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    category_id: int
    title: str
    description: str
    status: str
    created_at: datetime


class CommentCreate(BaseModel):
    content: str = Field(min_length=1)


class CommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    user_id: int
    content: str
    created_at: datetime
    is_staff_reply: bool


class TicketStatusUpdate(BaseModel):
    status: str = Field(
        pattern="^(new|in_progress|closed)$"
    )
    
    
class TicketResponseTime(BaseModel):
    ticket_id: int
    response_time_minutes: float | None
    response_time_limit: int
    within_limit: bool | None

class CategorySummary(BaseModel):
    category_id: int
    category_name: str
    open_tickets_count: int
    overdue_tickets_count: int
    overdue_percentage: float