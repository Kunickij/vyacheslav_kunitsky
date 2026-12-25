
import os

import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import User, Category
from app.routers.auth import get_current_user


load_dotenv()

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

if not TEST_DATABASE_URL:
    raise RuntimeError("TEST_DATABASE_URL не найдена в файле .env")


test_engine = create_engine(
    TEST_DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)


@pytest.fixture
def test_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    yield

    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture(autouse=True)
def override_database():
    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    yield

    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)

    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)


@pytest.fixture
def test_users():
    db = TestingSessionLocal()

    user = User(
        email="test_user@example.com",
        full_name="Тестовый пользователь",
        password_hash="test_hash",
        role="user",
    )

    admin = User(
        email="test_admin@example.com",
        full_name="Тестовый администратор",
        password_hash="test_hash",
        role="admin",
    )

    db.add_all([user, admin])
    db.commit()

    db.refresh(user)
    db.refresh(admin)

    yield {"user": user, "admin": admin}

    db.close()


@pytest.fixture
def test_category():
    db = TestingSessionLocal()

    category = Category(
        name="Тестовая категория",
        response_time_limit=60,
    )

    db.add(category)
    db.commit()
    db.refresh(category)

    yield category

    db.close()


@pytest.fixture
def client(test_users):
    from fastapi.testclient import TestClient

    app.dependency_overrides[get_current_user] = (
        lambda: test_users["user"]
    )

    return TestClient(app)


@pytest.fixture
def admin_client(test_users):
    from fastapi.testclient import TestClient

    app.dependency_overrides[get_current_user] = (
        lambda: test_users["admin"]
    )

    return TestClient(app)


@pytest.fixture(autouse=True)
def isolate_redis(monkeypatch):
    from app.routers import tickets

    monkeypatch.setattr(
        tickets.redis_client,
        "get",
        lambda key: None,
    )

    monkeypatch.setattr(
        tickets,
        "publish_event",
        lambda event_type, ticket_id: "test-event",
    )
