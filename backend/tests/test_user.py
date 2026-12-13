
import importlib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_ADDR", "localhost")
    monkeypatch.setenv("DB_USER", "test")
    monkeypatch.setenv("DB_PASSWORD", "test")
    monkeypatch.setenv("DB_NAME", "test")
    monkeypatch.setenv("DB_PORT", "5432")

    from user_backend.__main__ import app
    from user_backend.models.base import Base
    from user_backend.models.user import User

    db_session = importlib.import_module(
        "user_backend.db.session"
    )

    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False}
    )

    TestSession = sessionmaker(bind=engine)

    monkeypatch.setattr(db_session, "_session", TestSession)

    Base.metadata.create_all(engine)

    with TestSession() as db:
        db.add_all([
            User(id=1, name="Ivan Ivanov", age=21, male=True),
            User(id=2, name="Petr Petrov", age=22, male=True)
        ])
        db.commit()

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        engine.dispose()


def test_get_existed_user(client):
    """Получение существующего пользователя"""
    response = client.get("/api/v1/users/1")

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "Ivan Ivanov",
        "age": 21,
        "male": True
    }


def test_get_unexisted_user(client):
    """Получение несуществующего пользователя"""
    response = client.get("/api/v1/users/999")

    assert response.status_code == 404


def test_create_user_with_valid_data(client):
    """Создание пользователя с корректными данными"""
    response = client.post(
        "/api/v1/users/",
        json={"name": "New User", "age": 25, "male": True}
    )

    assert response.status_code == 201
    assert isinstance(response.json(), int)

    user_id = response.json()
    user_response = client.get(f"/api/v1/users/{user_id}")

    assert user_response.status_code == 200
    assert user_response.json()["name"] == "New User"


def test_create_user_with_invalid_data(client):
    """Создание пользователя с некорректными данными"""
    response = client.post(
        "/api/v1/users/",
        json={"name": "New User", "age": "invalid", "male": True}
    )

    assert response.status_code == 422


def test_update_user_name(client):
    """Изменение имени пользователя"""
    response = client.put(
        "/api/v1/users/1",
        json={"name": "Updated Ivan"}
    )

    assert response.status_code == 204

    user_response = client.get("/api/v1/users/1")
    assert user_response.status_code == 200
    assert user_response.json()["name"] == "Updated Ivan"


def test_delete_user(client):
    """Удаление пользователя"""
    response = client.post(
        "/api/v1/users/",
        json={"name": "Delete User", "age": 30, "male": True}
    )

    assert response.status_code == 201
    user_id = response.json()

    delete_response = client.delete(
        "/api/v1/users",
        params={"user_id": user_id}
    )

    assert delete_response.status_code == 204

    get_response = client.get(f"/api/v1/users/{user_id}")
    assert get_response.status_code == 404
