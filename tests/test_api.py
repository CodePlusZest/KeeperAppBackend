from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.db.base import Base
from app.db.session import get_db
from app.main import app


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def override_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_db
client = TestClient(app)


def setup_module() -> None:
    Base.metadata.create_all(bind=engine)


def teardown_module() -> None:
    Base.metadata.drop_all(bind=engine)


def test_health_check() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_register_login_and_create_user_note() -> None:
    register = client.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "email": "test@example.com",
            "password": "test-password",
        },
    )
    assert register.status_code == 201
    assert register.json()["user"]["email"] == "test@example.com"

    login = client.post(
        "/api/auth/login",
        json={"email": "test@example.com", "password": "test-password"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/notes",
        headers=headers,
        json={"title": "Private note", "content": "Only mine"},
    )
    assert created.status_code == 201
    assert created.json()["title"] == "Private note"

    listed = client.get("/api/notes", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_note_requires_authentication() -> None:
    response = client.get("/api/notes")
    assert response.status_code == 401


def test_duplicate_registration_is_rejected() -> None:
    payload = {
        "name": "Another User",
        "email": "test@example.com",
        "password": "another-password",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 409
