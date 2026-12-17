import argparse
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select, delete

from dotenv import load_dotenv
from sqlalchemy import create_engine, select, delete
from sqlalchemy.orm import sessionmaker

from app.auth import hash_password
from app.database import Base
from app.models import Category, Comment, Ticket, User

load_dotenv()

DATABASE_URL = os.getenv("SEED_DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError(
        "Укажи SEED_DATABASE_URL для выбора базы наполнения."
    )

engine = create_engine(
    DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


RANDOM = random.Random(42)

CATEGORIES = [
    ("Техническая поддержка", 60),
    ("Работа с аккаунтом", 120),
    ("Оплата и счета", 180),
    ("Доступ к сервисам", 90),
    ("Другое", 240),
    ("Регистрация", 60),
    ("Восстановление доступа", 90),
    ("Ошибки приложения", 120),
    ("Безопасность аккаунта", 60),
    ("Возврат средств", 180),
]

TICKET_TITLES = [
    "Не работает личный кабинет",
    "Не удаётся войти в аккаунт",
    "Ошибка при оплате",
    "Не открывается страница",
    "Проблема с доступом к сервису",
]

TICKET_DESCRIPTIONS = [
    "При попытке выполнить действие появляется сообщение об ошибке.",
    "Проблема возникает при использовании личного кабинета.",
    "После входа нужная функция работает некорректно.",
    "Пожалуйста, помогите разобраться с возникшей проблемой.",
]


def create_admin(db):
    admin = db.scalar(
        select(User).where(User.email == "seed_admin@example.com")
    )

    if admin is None:
        admin = User(
            email="seed_admin@example.com",
            full_name="Администратор поддержки",
            password_hash=hash_password("SeedAdminPassword123!"),
            role="admin",
        )
        db.add(admin)
        db.flush()

    return admin


def clear_seed_data(db):
    seed_users = db.scalars(
        select(User).where(
            User.email.like("seed_user_%@example.com")
        )
    ).all()

    user_ids = [user.id for user in seed_users]

    if user_ids:
        ticket_ids = db.scalars(
            select(Ticket.id).where(
                Ticket.user_id.in_(user_ids)
            )
        ).all()

        if ticket_ids:
            db.execute(
                delete(Comment).where(
                    Comment.ticket_id.in_(ticket_ids)
                )
            )
            db.execute(
                delete(Ticket).where(
                    Ticket.id.in_(ticket_ids)
                )
            )

        db.execute(
            delete(User).where(User.id.in_(user_ids))
        )

    db.commit()


def create_categories(db, count):
    categories = []

    for name, response_limit in CATEGORIES[:count]:
        category = db.scalar(
            select(Category).where(Category.name == name)
        )

        if category is None:
            category = Category(
                name=name,
                response_time_limit=response_limit,
            )
            db.add(category)
            db.flush()

        categories.append(category)

    return categories


def create_users(db, count):
    users = []

    for number in range(1, count + 1):
        user = User(
            email=f"seed_user_{number}@example.com",
            full_name=f"Тестовый пользователь {number}",
            password_hash=hash_password("SeedPassword123!"),
            role="user",
        )
        db.add(user)
        users.append(user)

        if number % 500 == 0:
            db.flush()

    db.flush()
    return users


def create_tickets(db, users, categories, count):
    tickets = []
    now = datetime.now(timezone.utc)

    for number in range(count):
        ticket = Ticket(
            user_id=RANDOM.choice(users).id,
            category_id=RANDOM.choice(categories).id,
            title=RANDOM.choice(TICKET_TITLES),
            description=RANDOM.choice(TICKET_DESCRIPTIONS),
            status=RANDOM.choice(
                ["new", "in_progress", "closed"]
            ),
            created_at=now - timedelta(
                minutes=RANDOM.randint(1, 60 * 24 * 30)
            ),
        )

        tickets.append(ticket)
        db.add(ticket)

        if len(tickets) >= 1000:
            db.flush()
            tickets.clear()

    db.flush()

    return db.scalars(
        select(Ticket).order_by(Ticket.id.desc()).limit(count)
    ).all()


def create_comments(db, tickets, admin, count):
    comments = []
    now = datetime.now(timezone.utc)

    for number in range(count):
        ticket = RANDOM.choice(tickets)
        is_staff_reply = number % 2 == 0

        comments.append(
            Comment(
                ticket_id=ticket.id,
                user_id=admin.id if is_staff_reply else ticket.user_id,
                content=(
                    "Ответ сотрудника службы поддержки."
                    if is_staff_reply
                    else "Дополнительная информация от пользователя."
                ),
                created_at=ticket.created_at + timedelta(
                    minutes=RANDOM.randint(
                        1,
                        max(
                            1,
                            int(
                                (now - ticket.created_at).total_seconds()
                                // 60
                            ),
                        ),
                    )
                ),
                is_staff_reply=is_staff_reply,
            )
        )

        if len(comments) >= 2000:
            db.add_all(comments)
            db.flush()
            comments.clear()

    if comments:
        db.add_all(comments)

    db.commit()


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--size",
        choices=["small", "large"],
        required=True,
    )

    args = parser.parse_args()

    if args.size == "small":
        user_count = 49
        category_count = 5
        ticket_count = 300
        comment_count = 900
    else:
        user_count = 3000
        category_count = 10
        ticket_count = 50_000
        comment_count = 150_000

    with SessionLocal() as db:
        try:
            clear_seed_data(db)

            admin = create_admin(db)
            categories = create_categories(db, category_count)
            users = create_users(db, user_count)

            db.flush()

            tickets = create_tickets(
                db, users, categories, ticket_count
            )

            create_comments(
                db, tickets, admin, comment_count
            )

            print("Наполнение базы завершено.")
            print(f"Пользователей: {user_count}")
            print(f"Категорий: {category_count}")
            print(f"Заявок: {ticket_count}")
            print(f"Комментариев: {comment_count}")

        except Exception:
            db.rollback()
            raise


if __name__ == "__main__":
    main()