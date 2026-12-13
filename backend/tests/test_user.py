import os

os.environ.setdefault("DB_ADDR", "localhost")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "test")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from user_backend.__main__ import app
from user_backend.db import session as db_session
from user_backend.models.base import Base


# Отдельная in-memory БД для тестов: production-база не затрагивается.
test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

db_session.engine = test_engine
db_session._session = TestSession

Base.metadata.create_all(test_engine)
client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(test_engine)
    Base.metadata.create_all(test_engine)
    yield


def create_user(name="Alex Smith", age=21, male=True):
    response = client.post(
        "/api/v1/users/",
        json={"name": name, "age": age, "male": male},
    )
    assert response.status_code == 201
    return response.json()


def test_get_users_empty():
    """Пустой список пользователей."""
    response = client.get("/api/v1/users/")
    assert response.status_code == 200
    assert response.json() == []


def test_create_and_get_user():
    """Создание пользователя и получение его по id."""
    user_id = create_user()

    response = client.get(f"/api/v1/users/{user_id}")
    assert response.status_code == 200
    assert response.json() == {
        "id": user_id,
        "name": "Alex Smith",
        "age": 21,
        "male": True,
    }

    response = client.get("/api/v1/users/")
    assert response.status_code == 200
    assert response.json() == [
        {
            "id": user_id,
            "name": "Alex Smith",
            "age": 21,
            "male": True,
        }
    ]


def test_get_unexisted_user():
    """Получение несуществующего пользователя."""
    response = client.get("/api/v1/users/999")
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_update_user():
    """Обновление имени, возраста и признака male."""
    user_id = create_user()

    response = client.put(
        f"/api/v1/users/{user_id}",
        json={"name": "Tyler Derden", "age": 22, "male": False},
    )
    assert response.status_code == 204

    response = client.get(f"/api/v1/users/{user_id}")
    assert response.status_code == 200
    assert response.json() == {
        "id": user_id,
        "name": "Tyler Derden",
        "age": 22,
        "male": False,
    }


def test_delete_user():
    """Удаление пользователя и проверка отсутствия записи."""
    user_id = create_user()

    response = client.delete("/api/v1/users", params={"user_id": user_id})
    assert response.status_code == 204

    response = client.get(f"/api/v1/users/{user_id}")
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_create_user_with_invalid_age():
    """Валидация входного JSON: возраст должен быть целым числом."""
    response = client.post(
        "/api/v1/users/",
        json={"name": "Invalid User", "age": "not-a-number", "male": True},
    )
    assert response.status_code == 422
