
from app.models import User
def create_ticket_with_reply(
    db,
    test_users,
    test_category,
    reply_minutes=None,
):
    from datetime import datetime, timedelta, timezone

    from app.models import Ticket, Comment

    created_at = datetime.now(timezone.utc) - timedelta(hours=2)

    ticket = Ticket(
        user_id=test_users["user"].id,
        category_id=test_category.id,
        title="Тестовая заявка",
        description="Описание тестовой заявки",
        status="new",
        created_at=created_at,
    )

    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    if reply_minutes is not None:
        comment = Comment(
            ticket_id=ticket.id,
            user_id=test_users["admin"].id,
            content="Ответ администратора",
            created_at=created_at + timedelta(minutes=reply_minutes),
            is_staff_reply=True,
        )

        db.add(comment)
        db.commit()

    return ticket.id


def test_create_ticket(client, test_category):
    response = client.post(
        "/tickets/",
        json={
            "title": "Тестовая заявка",
            "description": "Описание тестовой заявки",
            "category_id": test_category.id,
        },
    )

    assert response.status_code == 201
    data = response.json()

    assert data["title"] == "Тестовая заявка"
    assert data["description"] == "Описание тестовой заявки"
    assert data["category_id"] == test_category.id


def test_create_ticket_invalid_category(client):
    response = client.post(
        "/tickets/",
        json={
            "title": "Тестовая заявка",
            "description": "Описание тестовой заявки",
            "category_id": 999999,
        },
    )

    assert response.status_code == 404


def test_create_ticket_short_title(client, test_category):
    response = client.post(
        "/tickets/",
        json={
            "title": "А",
            "description": "Описание тестовой заявки",
            "category_id": test_category.id,
        },
    )

    assert response.status_code == 422


def test_response_time_within_limit(
    client, test_db, test_users, test_category
):
    ticket_id = create_ticket_with_reply(
        test_db,
        test_users,
        test_category,
        reply_minutes=30,
    )

    response = client.get(
        f"/tickets/{ticket_id}/response-time"
    )

    assert response.status_code == 200
    data = response.json()

    assert data["response_time_minutes"] == 30
    assert data["within_limit"] is True


def test_response_time_exceeds_limit(
    client, test_db, test_users, test_category
):
    ticket_id = create_ticket_with_reply(
        test_db,
        test_users,
        test_category,
        reply_minutes=90,
    )

    response = client.get(
        f"/tickets/{ticket_id}/response-time"
    )

    assert response.status_code == 200
    data = response.json()

    assert data["response_time_minutes"] == 90
    assert data["within_limit"] is False


def test_response_time_without_staff_reply(
    client, test_db, test_users, test_category
):
    ticket_id = create_ticket_with_reply(
        test_db,
        test_users,
        test_category,
    )

    response = client.get(
        f"/tickets/{ticket_id}/response-time"
    )

    assert response.status_code == 200
    data = response.json()

    assert data["response_time_minutes"] is None
    assert data["within_limit"] is None

def test_categories_summary(
    admin_client, test_db, test_users, test_category
):
    from datetime import datetime, timedelta, timezone
    from app.models import Ticket, Comment

    created_at = datetime.now(timezone.utc) - timedelta(hours=2)

    ticket = Ticket(
        user_id=test_users["user"].id,
        category_id=test_category.id,
        title="Просроченная заявка",
        description="Описание просроченной заявки",
        status="new",
        created_at=created_at,
    )

    test_db.add(ticket)
    test_db.commit()
    test_db.refresh(ticket)

    comment = Comment(
        ticket_id=ticket.id,
        user_id=test_users["admin"].id,
        content="Ответ администратора",
        created_at=created_at + timedelta(minutes=90),
        is_staff_reply=True,
    )

    test_db.add(comment)
    test_db.commit()

    response = admin_client.get("/tickets/summary/categories")

    assert response.status_code == 200

    data = response.json()
    category_summary = next(
        item for item in data
        if item["category_id"] == test_category.id
    )

    assert category_summary["open_tickets_count"] == 1
    assert category_summary["overdue_tickets_count"] == 1
    assert category_summary["overdue_percentage"] == 100.0  

def test_user_cannot_access_categories_summary(client):
    response = client.get("/tickets/summary/categories")

    assert response.status_code == 403


def test_closed_ticket_not_in_categories_summary(
    admin_client, test_db, test_users, test_category
):
    from app.models import Ticket

    ticket = Ticket(
        user_id=test_users["user"].id,
        category_id=test_category.id,
        title="Закрытая заявка",
        description="Описание закрытой заявки",
        status="closed",
    )

    test_db.add(ticket)
    test_db.commit()

    response = admin_client.get("/tickets/summary/categories")

    assert response.status_code == 200

    data = response.json()
    category_summary = next(
        item for item in data
        if item["category_id"] == test_category.id
    )

    assert category_summary["open_tickets_count"] == 0
    assert category_summary["overdue_tickets_count"] == 0
    assert category_summary["overdue_percentage"] == 0.0

def test_response_time_uses_first_staff_reply(
    client, test_db, test_users, test_category
):
    from datetime import datetime, timedelta, timezone
    from app.models import Ticket, Comment

    created_at = datetime.now(timezone.utc) - timedelta(hours=2)

    ticket = Ticket(
        user_id=test_users["user"].id,
        category_id=test_category.id,
        title="Заявка с несколькими ответами",
        description="Проверка первого ответа сотрудника",
        status="new",
        created_at=created_at,
    )

    test_db.add(ticket)
    test_db.commit()
    test_db.refresh(ticket)

    comments = [
        Comment(
            ticket_id=ticket.id,
            user_id=test_users["admin"].id,
            content="Первый ответ",
            created_at=created_at + timedelta(minutes=30),
            is_staff_reply=True,
        ),
        Comment(
            ticket_id=ticket.id,
            user_id=test_users["admin"].id,
            content="Второй ответ",
            created_at=created_at + timedelta(minutes=90),
            is_staff_reply=True,
        ),
    ]

    test_db.add_all(comments)
    test_db.commit()

    response = client.get(
        f"/tickets/{ticket.id}/response-time"
    )

    assert response.status_code == 200
    data = response.json()

    assert data["response_time_minutes"] == 30
    assert data["within_limit"] is True    


def test_user_cannot_access_another_users_ticket(
    client, test_db, test_users, test_category
):
    from app.models import Ticket

    another_user = User(
        email="another_user@example.com",
        full_name="Другой пользователь",
        password_hash="test_hash",
        role="user",
    )

    test_db.add(another_user)
    test_db.commit()
    test_db.refresh(another_user)

    ticket = Ticket(
        user_id=another_user.id,
        category_id=test_category.id,
        title="Чужая заявка",
        description="Заявка другого пользователя",
        status="new",
    )

    test_db.add(ticket)
    test_db.commit()
    test_db.refresh(ticket)

    response = client.get(f"/tickets/{ticket.id}")

    assert response.status_code == 404


def test_user_cannot_change_ticket_status(
    client, test_db, test_users, test_category
):
    from app.models import Ticket

    ticket = Ticket(
        user_id=test_users["user"].id,
        category_id=test_category.id,
        title="Проверка изменения статуса",
        description="Проверка прав обычного пользователя",
        status="new",
    )

    test_db.add(ticket)
    test_db.commit()
    test_db.refresh(ticket)

    response = client.patch(
        f"/tickets/{ticket.id}/status",
        json={"status": "closed"},
    )

    assert response.status_code == 403    


def test_admin_can_change_ticket_status(
    admin_client, test_db, test_users, test_category
):
    from app.models import Ticket

    ticket = Ticket(
        user_id=test_users["user"].id,
        category_id=test_category.id,
        title="Проверка статуса администратором",
        description="Администратор меняет статус заявки",
        status="new",
    )

    test_db.add(ticket)
    test_db.commit()
    test_db.refresh(ticket)

    response = admin_client.patch(
        f"/tickets/{ticket.id}/status",
        json={"status": "closed"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "closed"    


def test_invalid_ticket_status(
    admin_client, test_db, test_users, test_category
):
    from app.models import Ticket

    ticket = Ticket(
        user_id=test_users["user"].id,
        category_id=test_category.id,
        title="Проверка недопустимого статуса",
        description="Проверяем валидацию статуса заявки",
        status="new",
    )

    test_db.add(ticket)
    test_db.commit()
    test_db.refresh(ticket)

    response = admin_client.patch(
        f"/tickets/{ticket.id}/status",
        json={"status": "invalid_status"},
    )

    assert response.status_code == 422


def test_filter_tickets_by_status_and_category(
    client, test_db, test_users, test_category
):
    from app.models import Ticket

    tickets = [
        Ticket(
            user_id=test_users["user"].id,
            category_id=test_category.id,
            title="Новая заявка",
            description="Описание новой заявки",
            status="new",
        ),
        Ticket(
            user_id=test_users["user"].id,
            category_id=test_category.id,
            title="Закрытая заявка",
            description="Описание закрытой заявки",
            status="closed",
        ),
    ]

    test_db.add_all(tickets)
    test_db.commit()

    response = client.get(
        "/tickets/",
        params={
            "status": "new",
            "category_id": test_category.id,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["title"] == "Новая заявка"
    assert data[0]["status"] == "new"   


def test_tickets_pagination(
    client, test_db, test_users, test_category
):
    from app.models import Ticket

    tickets = []

    for i in range(5):
        tickets.append(
            Ticket(
                user_id=test_users["user"].id,
                category_id=test_category.id,
                title=f"Заявка номер {i}",
                description="Описание тестовой заявки",
                status="new",
            )
        )

    test_db.add_all(tickets)
    test_db.commit()

    response_page_1 = client.get(
        "/tickets/",
        params={"page": 1, "page_size": 2},
    )

    response_page_2 = client.get(
        "/tickets/",
        params={"page": 2, "page_size": 2},
    )

    assert response_page_1.status_code == 200
    assert response_page_2.status_code == 200

    page_1 = response_page_1.json()
    page_2 = response_page_2.json()

    assert len(page_1) == 2
    assert len(page_2) == 2

    page_1_ids = {ticket["id"] for ticket in page_1}
    page_2_ids = {ticket["id"] for ticket in page_2}

    assert page_1_ids.isdisjoint(page_2_ids)       


def test_tickets_pagination_validation(client):
    invalid_params = [
        {"page": 0},
        {"page": -1},
        {"page_size": 0},
        {"page_size": 101},
    ]

    for params in invalid_params:
        response = client.get("/tickets/", params=params)

        assert response.status_code == 422  


def test_user_cannot_access_another_users_comments(
    client, test_db, test_users, test_category
):
    from app.models import User, Ticket

    another_user = User(
        email="another_comments_user@example.com",
        full_name="Другой пользователь",
        password_hash="test_hash",
        role="user",
    )

    test_db.add(another_user)
    test_db.commit()
    test_db.refresh(another_user)

    ticket = Ticket(
        user_id=another_user.id,
        category_id=test_category.id,
        title="Чужая заявка",
        description="Проверка доступа к комментариям",
        status="new",
    )

    test_db.add(ticket)
    test_db.commit()
    test_db.refresh(ticket)

    response = client.get(
        f"/tickets/{ticket.id}/comments"
    )

    assert response.status_code == 404       


def test_create_empty_comment(client, test_db, test_users, test_category):
    from app.models import Ticket

    ticket = Ticket(
        user_id=test_users["user"].id,
        category_id=test_category.id,
        title="Заявка для проверки комментария",
        description="Проверяем валидацию комментария",
        status="new",
    )

    test_db.add(ticket)
    test_db.commit()
    test_db.refresh(ticket)

    response = client.post(
        f"/tickets/{ticket.id}/comments",
        json={"content": ""},
    )

    assert response.status_code == 422         
    