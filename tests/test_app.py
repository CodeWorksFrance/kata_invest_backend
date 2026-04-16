import sqlite3
from pathlib import Path
from typing import Iterator

import pytest
from flask import Flask
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from invest.app import get_user_id, create_app, open_db, get_documents, run_script


@pytest.fixture
def test_db() -> Iterator[sqlite3.Connection]:
    db = open_db()
    run_script(db, Path("reset.sql"))
    run_script(db, Path("tests/populate.sql"))

    yield db
    db.close()


def test_reject_bad_password(test_db: sqlite3.Connection) -> None:
    assert not get_user_id(test_db, "admin", "bad pass")


def test_reject_unknown_user(test_db: sqlite3.Connection) -> None:
    assert not get_user_id(test_db, "unknown", "password")


def test_accept_correct_password(test_db: sqlite3.Connection) -> None:
    assert get_user_id(test_db, "admin", "password")


def test_list_documents_by_owner_and_title(test_db: sqlite3.Connection) -> None:
    found = get_documents(test_db, user_id=1, pattern="two")
    assert found == [{"title": "two", "path": "two.txt", "security_level": "public"}]


@pytest.fixture
def app(test_db: sqlite3.Connection, tmp_path: Path) -> Flask:
    app = create_app(
        test_db=test_db,
        test_docs_path=tmp_path,
    )
    app.config.update({"TESTING": True})

    return app


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    return app.test_client()


def test_index_not_logged_in(client: FlaskClient) -> None:
    response = client.get("/")
    assert response.status_code == 302


def ensure_user_is_logged(client: FlaskClient) -> TestResponse:
    return client.post("/login", data={"username": "user", "password": "password"})


@pytest.fixture
def logged_in_user(client: FlaskClient) -> None:
    ensure_user_is_logged(client)


def test_successful_login_redirects_to_index(
    client: FlaskClient,
) -> None:
    response = ensure_user_is_logged(client)
    assert response.status_code == 302
    assert response.location == "/"

    response = client.get("/")
    assert response.status_code == 200
    assert "Hello, user" in response.text


def test_can_search_for_documents(client: FlaskClient, logged_in_user: None) -> None:
    response = client.post("/search", data={"pattern": "one"})
    assert response.status_code == 200


def test_can_download_a_doc(client: FlaskClient, tmp_path: Path) -> None:
    (tmp_path / "test.txt").write_text("hello")
    response = client.get("/doc/test.txt")
    assert response.status_code == 200
    assert response.data == b"hello"


def test_api_list_users(client: FlaskClient) -> None:
    response = client.get("/api/users", data={"pattern": "one"})
    assert response.status_code == 200
    assert response.json == ["admin", "user"]
