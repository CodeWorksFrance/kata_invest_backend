import logging
import os
import sqlite3
from hashlib import md5
from pathlib import Path
from typing import Any, TypedDict

import click
from dotenv import load_dotenv
from flask import (
    Flask,
    Response,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from flask_cors import CORS

load_dotenv()



TOKENS: dict[str, str] = {}

JsonWithStatus = tuple[dict[str, Any], int]


class Document(TypedDict):
    title: str
    path: str
    security_level: str


def open_db(path: Path | None = None) -> sqlite3.Connection:
    if path:
        db = sqlite3.connect(str(path))
    else:
        db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    return db


def run_script(db: sqlite3.Connection, script_path: Path) -> None:
    print("Running", script_path)
    script = script_path.read_text()
    db.executescript(script)


def get_user_id(db: sqlite3.Connection, username: str, password: str) -> int | None:
    cursor = db.cursor()
    query = "SELECT id, hashed_password FROM user WHERE username = ?"
    rows = cursor.execute(query, (username,))
    result = rows.fetchone()
    if not result:
        return None

    expected_hash = result["hashed_password"]
    logging.debug("expected hash: %s", expected_hash)

    hasher = md5()
    hasher.update(password.encode())
    actual_hash = hasher.hexdigest()

    if expected_hash != actual_hash:
        return None

    user_id: int = result["id"]
    return user_id


def get_users(db: sqlite3.Connection) -> list[str]:
    cursor = db.cursor()

    query = "SELECT username FROM user"
    rows = cursor.execute(query)
    return [r["username"] for r in rows.fetchall()]


def get_documents(
    db: sqlite3.Connection, *, user_id: int, pattern: str
) -> list[Document]:
    query = f"""
        SELECT
            title, path, security_level from document
        WHERE
            title LIKE '%{pattern}%'
        AND
            owner_id = {user_id}
    """
    logging.info(query)
    cursor = db.cursor()

    rows = cursor.execute(query)
    return [dict(r) for r in rows]  # type: ignore[misc]


def create_app(
    test_db: sqlite3.Connection | None = None,
    test_docs_path: Path | None = None,
) -> Flask:
    docs_path = test_docs_path or Path(os.environ["INVEST_DOCS_PATH"]).absolute()

    format = "%(asctime)s %(message)s"
    log_path = os.environ.get("INVEST_LOG_PATH")
    log_config = {
        'level': logging.DEBUG,
        'format': format
    }
    if log_path:
        log_config["filename"] = log_path

    logging.basicConfig(**log_config)

    def get_db() -> sqlite3.Connection:
        if test_db:
            return test_db

        db_path = Path(os.environ["INVEST_DB"])
        db = getattr(g, "_database", None)
        if db is None:
            db = g._database = open_db(Path(db_path))

        return db

    app = Flask(__name__)
    app.secret_key = os.environ["FLASK_SECRET"]
    CORS(app)

    @app.teardown_appcontext
    def close_connection(*args: Any) -> None:
        db = getattr(g, "_database", None)
        if db is not None:
            db.close()

    @app.before_request
    def log_request() -> None:
        path = request.path
        method = request.method
        user_agent = request.headers.get("user-agent")
        app.logger.info(f"< {method} {path} - {user_agent}")

    @app.after_request
    def after_request(response: Response) -> Response:
        status = response.status
        app.logger.info(f"> {status}")
        return response

    @app.before_request
    def load_logged_in_user() -> None:
        user_id = session.get("user_id")

        if user_id is None:
            g.user = None
        else:
            g.user = (
                get_db()
                .execute("SELECT username, id FROM user WHERE id = ?", (user_id,))
                .fetchone()
            )

    @app.route("/login", methods=("GET", "POST"))
    def login() -> Any:
        if request.method == "POST":
            username = request.form["username"]
            password = request.form["password"]
            db = get_db()

            user_id = get_user_id(db, username, password)
            if not user_id:
                return render_template("login.html", error="invalid user or password")

            session.clear()
            session["user_id"] = user_id
            return redirect(url_for("index"))

        return render_template("login.html")

    @app.route("/logout")
    def logout() -> Any:
        session.clear()
        return redirect(url_for("index"))

    @app.get("/")
    def index() -> Any:
        if g.user is None:
            return redirect(url_for("login"))

        return render_template("index.html", user=g.user)

    @app.post("/search")
    def search() -> Any:
        if g.user is None:
            return redirect(url_for("login"))
        form = request.form
        pattern = form.get("pattern")
        if not pattern:
            return render_template("index.html", user=g.user)

        db = get_db()
        documents = get_documents(db, user_id=g.user["id"], pattern=pattern)

        return render_template(
            "documents.html", user=g.user, documents=documents, pattern=pattern
        )

    @app.get("/doc/<name>")
    def get_doc(name: str) -> Any:

        return send_from_directory(docs_path, name)

    @app.get("/api/users")
    def list_users() -> Any:
        # TODO: this API is no longer used
        db = get_db()
        return get_users(db)

    @app.get("/api/doc")
    def get_doc_contents() -> Any:
        # TODO: this API is no longer used
        path = request.args.get("path")
        if not path:
            return "path not set", 400
        full_path = docs_path / path
        return full_path.read_text()


    @app.cli.command("reset-db")
    @click.argument("populate_script_path", type=Path)
    def reset_db(populate_script_path: Path) -> None:
        db = get_db()
        run_script(db, Path("reset.sql"))
        run_script(db, script_path=populate_script_path)

    return app
