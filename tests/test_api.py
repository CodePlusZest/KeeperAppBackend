from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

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


def auth_headers(email: str = "test@example.com", password: str = "test-password") -> dict[str, str]:
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_health_check() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_register_login_and_create_user_note() -> None:
    register = client.post(
        "/api/auth/register",
        json={
            "first_name": "Test",
            "last_name": "User",
            "email": "test@example.com",
            "password": "test-password",
        },
    )
    assert register.status_code == 201
    assert register.json()["user"]["email"] == "test@example.com"

    headers = auth_headers()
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


def test_search_pin_and_archive_note() -> None:
    headers = auth_headers()
    created = client.post(
        "/api/notes",
        headers=headers,
        json={"title": "Search target", "content": "Unique keeper text"},
    )
    note_id = created.json()["id"]

    search = client.get("/api/notes/search?q=Unique", headers=headers)
    assert search.status_code == 200
    assert len(search.json()) == 1

    pinned = client.patch(f"/api/notes/{note_id}/pin", headers=headers)
    assert pinned.status_code == 200
    assert pinned.json()["pinned"] is True

    archived = client.patch(
        f"/api/notes/{note_id}/archive",
        headers=headers,
        json={"archived": True},
    )
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"

    archived_notes = client.get(
        "/api/notes?status=archived",
        headers=headers,
    )
    assert archived_notes.status_code == 200
    assert [item["id"] for item in archived_notes.json()] == [note_id]

    archive_search = client.get(
        "/api/notes/search?q=Unique&status=archived",
        headers=headers,
    )
    assert archive_search.status_code == 200
    assert [item["id"] for item in archive_search.json()] == [note_id]


def test_note_requires_authentication_and_blocks_other_users() -> None:
    unauthenticated = client.get("/api/notes")
    assert unauthenticated.status_code == 401

    first_headers = auth_headers()
    created = client.post(
        "/api/notes",
        headers=first_headers,
        json={"title": "First user note", "content": "Private"},
    )
    note_id = created.json()["id"]

    client.post(
        "/api/auth/register",
        json={
            "first_name": "Second",
            "last_name": "User",
            "email": "second@example.com",
            "password": "second-password",
        },
    )
    second_headers = auth_headers("second@example.com", "second-password")
    blocked = client.get(f"/api/notes/{note_id}", headers=second_headers)
    assert blocked.status_code == 404


def test_duplicate_registration_is_rejected() -> None:
    payload = {
        "first_name": "Another",
        "last_name": "User",
        "email": "test@example.com",
        "password": "another-password",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 409


def test_theme_preference_is_persisted_per_authenticated_user() -> None:
    first_headers = auth_headers()

    initial = client.get("/api/users/me/preferences", headers=first_headers)
    assert initial.status_code == 200
    assert initial.json() == {"theme_preference": "light"}

    updated = client.patch(
        "/api/users/me/preferences",
        headers=first_headers,
        json={"theme_preference": "dark"},
    )
    assert updated.status_code == 200
    assert updated.json() == {"theme_preference": "dark"}

    second_user = client.post(
        "/api/auth/register",
        json={
            "first_name": "Theme",
            "last_name": "User",
            "email": "theme@example.com",
            "password": "theme-password",
        },
    )
    assert second_user.status_code == 201
    second_headers = auth_headers("theme@example.com", "theme-password")
    second_preference = client.get(
        "/api/users/me/preferences",
        headers=second_headers,
    )
    assert second_preference.status_code == 200
    assert second_preference.json() == {"theme_preference": "light"}


def test_theme_preference_requires_authentication_and_valid_value() -> None:
    unauthenticated = client.get("/api/users/me/preferences")
    assert unauthenticated.status_code == 401

    headers = auth_headers()
    invalid = client.patch(
        "/api/users/me/preferences",
        headers=headers,
        json={"theme_preference": "sepia"},
    )
    assert invalid.status_code == 422


def test_profile_can_be_read_and_updated() -> None:
    headers = auth_headers()

    profile = client.get("/api/users/me/profile", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["first_name"] == "Test"
    assert profile.json()["last_name"] == "User"
    assert profile.json()["birthday"] is None
    assert profile.json()["created_at"]

    updated = client.patch(
        "/api/users/me/profile",
        headers=headers,
        json={
            "first_name": "Updated",
            "last_name": "Person",
            "birthday": "1990-04-15",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["first_name"] == "Updated"
    assert updated.json()["last_name"] == "Person"
    assert updated.json()["birthday"] == "1990-04-15"

    persisted = client.get("/api/users/me/profile", headers=headers)
    assert persisted.json()["first_name"] == "Updated"
    assert persisted.json()["last_name"] == "Person"
    assert persisted.json()["birthday"] == "1990-04-15"


def test_profile_requires_authentication_and_non_blank_names() -> None:
    unauthenticated = client.get("/api/users/me/profile")
    assert unauthenticated.status_code == 401

    headers = auth_headers()
    blank_name = client.patch(
        "/api/users/me/profile",
        headers=headers,
        json={"first_name": " ", "last_name": "User", "birthday": None},
    )
    assert blank_name.status_code == 422
