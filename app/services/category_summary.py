from datetime import datetime, timezone

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models import Category, Comment, Ticket


def calculate_categories_summary(db: Session) -> list[dict]:
    """Calculate category summary using a single SQL query."""

    first_replies = (
        select(
            Comment.ticket_id.label("ticket_id"),
            func.min(Comment.created_at).label("first_reply_at"),
        )
        .where(Comment.is_staff_reply.is_(True))
        .group_by(Comment.ticket_id)
        .subquery()
    )

    query = (
        select(
            Category.id,
            Category.name,
            Category.response_time_limit,
            Ticket.id,
            Ticket.created_at,
            first_replies.c.first_reply_at,
        )
        .select_from(Category)
        .outerjoin(
            Ticket,
            and_(
                Ticket.category_id == Category.id,
                Ticket.status.in_(["new", "in_progress"]),
            ),
        )
        .outerjoin(
            first_replies,
            first_replies.c.ticket_id == Ticket.id,
        )
        .order_by(Category.id)
    )

    rows = db.execute(query).all()
    current_time = datetime.now(timezone.utc)

    summaries = {}

    for row in rows:
        category_id = row[0]

        if category_id not in summaries:
            summaries[category_id] = {
                "category_id": category_id,
                "category_name": row[1],
                "open_tickets_count": 0,
                "overdue_tickets_count": 0,
                "overdue_percentage": 0.0,
            }

        ticket_id = row[3]

        if ticket_id is None:
            continue

        summary = summaries[category_id]
        summary["open_tickets_count"] += 1

        end_time = row[5] or current_time
        response_minutes = (
            end_time - row[4]
        ).total_seconds() / 60

        if response_minutes > row[2]:
            summary["overdue_tickets_count"] += 1

    result = list(summaries.values())

    for summary in result:
        total = summary["open_tickets_count"]
        overdue = summary["overdue_tickets_count"]

        summary["overdue_percentage"] = (
            round(overdue / total * 100, 2)
            if total > 0 else 0.0
        )

    return result
