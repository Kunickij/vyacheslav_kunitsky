
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.auth import get_current_user
from app.models import Category, Comment, Ticket, User
from app.schemas import (
    CommentCreate,
    CommentResponse,
    TicketCreate,
    TicketResponse,
    TicketStatusUpdate,
    TicketResponseTime,
    CategorySummary,
)


router = APIRouter(prefix="/tickets", tags=["Заявки"])


@router.post(
    "/",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED
)
def create_ticket(
    ticket_data: TicketCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    category = db.get(Category, ticket_data.category_id)

    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Категория не найдена"
        )

    ticket = Ticket(
        user_id=current_user.id,
        category_id=ticket_data.category_id,
        title=ticket_data.title,
        description=ticket_data.description,
    )

    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    return ticket


@router.get(
    "/summary/categories",
    response_model=list[CategorySummary]
)
def get_categories_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав для просмотра сводки"
        )

    categories = db.scalars(
        select(Category).order_by(Category.id)
    ).all()

    summary = []
    current_time = datetime.now(timezone.utc)

    for category in categories:
        open_tickets = db.scalars(
            select(Ticket).where(
                Ticket.category_id == category.id,
                Ticket.status.in_(["new", "in_progress"])
            )
        ).all()

        overdue_count = 0

        for ticket in open_tickets:
            first_reply_time = db.scalar(
                select(func.min(Comment.created_at)).where(
                    Comment.ticket_id == ticket.id,
                    Comment.is_staff_reply.is_(True)
                )
            )

            end_time = first_reply_time or current_time

            response_minutes = (
                end_time - ticket.created_at
            ).total_seconds() / 60

            if response_minutes > category.response_time_limit:
                overdue_count += 1

        total_open = len(open_tickets)

        overdue_percentage = (
            round(overdue_count / total_open * 100, 2)
            if total_open > 0 else 0.0
        )

        summary.append({
            "category_id": category.id,
            "category_name": category.name,
            "open_tickets_count": total_open,
            "overdue_tickets_count": overdue_count,
            "overdue_percentage": overdue_percentage,
        })

    return summary


@router.get("/", response_model=list[TicketResponse])
def get_tickets(
    status_filter: str | None = Query(default=None, alias="status"),
    category_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Ticket).where(Ticket.user_id == current_user.id)

    if status_filter is not None:
        query = query.where(Ticket.status == status_filter)

    if category_id is not None:
        query = query.where(Ticket.category_id == category_id)

    query = (
        query
        .order_by(Ticket.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    tickets = db.scalars(query).all()
    return tickets


@router.get("/{ticket_id}")
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = db.get(Ticket, ticket_id)

    if ticket is None or ticket.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Заявка не найдена"
        )

    return {
        "id": ticket.id,
        "title": ticket.title,
        "description": ticket.description,
        "status": ticket.status,
        "created_at": ticket.created_at,
        "author": {
            "id": ticket.user.id,
            "full_name": ticket.user.full_name,
            "email": ticket.user.email,
        },
        "category": {
            "id": ticket.category.id,
            "name": ticket.category.name,
            "response_time_limit": ticket.category.response_time_limit,
        },
    }


@router.patch("/{ticket_id}/status", response_model=TicketResponse)
def update_ticket_status(
    ticket_id: int,
    status_data: TicketStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав для изменения статуса"
        )

    ticket = db.get(Ticket, ticket_id)

    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Заявка не найдена"
        )

    ticket.status = status_data.status

    db.commit()
    db.refresh(ticket)

    return ticket


@router.get(
    "/{ticket_id}/response-time",
    response_model=TicketResponseTime
)
def get_ticket_response_time(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = db.get(Ticket, ticket_id)

    if ticket is None or (
        ticket.user_id != current_user.id
        and current_user.role != "admin"
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Заявка не найдена"
        )

    first_reply_time = db.scalar(
        select(func.min(Comment.created_at)).where(
            Comment.ticket_id == ticket_id,
            Comment.is_staff_reply.is_(True)
        )
    )

    if first_reply_time is None:
        return {
            "ticket_id": ticket.id,
            "response_time_minutes": None,
            "response_time_limit": ticket.category.response_time_limit,
            "within_limit": None,
        }

    response_time = (
        first_reply_time - ticket.created_at
    ).total_seconds() / 60

    return {
        "ticket_id": ticket.id,
        "response_time_minutes": round(response_time, 2),
        "response_time_limit": ticket.category.response_time_limit,
        "within_limit": response_time <= ticket.category.response_time_limit,
    }


@router.get(
    "/{ticket_id}/comments",
    response_model=list[CommentResponse]
)
def get_ticket_comments(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = db.get(Ticket, ticket_id)

    if ticket is None or ticket.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Заявка не найдена"
        )

    comments = db.scalars(
        select(Comment)
        .where(Comment.ticket_id == ticket_id)
        .order_by(Comment.created_at)
    ).all()

    return comments


@router.post(
    "/{ticket_id}/comments",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED
)
def create_ticket_comment(
    ticket_id: int,
    comment_data: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = db.get(Ticket, ticket_id)

    if ticket is None or ticket.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Заявка не найдена"
        )

    comment = Comment(
        ticket_id=ticket_id,
        user_id=current_user.id,
        content=comment_data.content,
        is_staff_reply=current_user.role == "admin",
    )

    db.add(comment)
    db.commit()
    db.refresh(comment)

    return comment
