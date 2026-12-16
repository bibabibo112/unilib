"""Shared isolated Flask test environment for the white-box test cases."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_SANDBOX = tempfile.TemporaryDirectory(prefix="unilib-whitebox-")
SANDBOX_ROOT = Path(_SANDBOX.name)
SANDBOX_BACKEND = SANDBOX_ROOT / "backend"
SANDBOX_FRONTEND = SANDBOX_ROOT / "frontend"
SANDBOX_BACKEND.mkdir()
SANDBOX_FRONTEND.mkdir()
(SANDBOX_BACKEND / "instance").mkdir()

shutil.copy2(ROOT / "backend" / "app.py", SANDBOX_BACKEND / "app.py")
shutil.copy2(ROOT / "backend" / "faq_service.py", SANDBOX_BACKEND / "faq_service.py")
faq_path = ROOT / "backend" / "instance" / "faq.json"
if faq_path.exists():
    shutil.copy2(faq_path, SANDBOX_BACKEND / "instance" / "faq.json")
shutil.copytree(ROOT / "frontend", SANDBOX_FRONTEND, dirs_exist_ok=True)

sys.path.insert(0, str(SANDBOX_BACKEND))
import faq_service as faq_module  # noqa: E402
import app as app_module  # noqa: E402

app_module.app.config.update(TESTING=False, PROPAGATE_EXCEPTIONS=False)


def reset_database() -> None:
    with app_module.app.app_context():
        app_module.db.session.remove()
        app_module.db.drop_all()
        app_module.db.create_all()


class WhiteBoxTestCase(unittest.TestCase):
    def setUp(self) -> None:
        reset_database()
        self.client = app_module.app.test_client()

    def create_user(self, username: str = "student01", password: str = "123456"):
        with app_module.app.app_context():
            user = app_module.User(username=username)
            user.set_password(password)
            app_module.db.session.add(user)
            app_module.db.session.commit()
            return user.id

    def create_book(
        self,
        title: str = "Python Programming",
        author: str = "Guido",
        isbn: str | None = None,
        available: bool = True,
    ):
        with app_module.app.app_context():
            book = app_module.Book(
                title=title,
                author=author,
                isbn=isbn,
                available=available,
            )
            app_module.db.session.add(book)
            app_module.db.session.commit()
            return book.id

    def set_session(self, user_id: int, username: str = "student01") -> None:
        with self.client.session_transaction() as session:
            session["user_id"] = user_id
            session["username"] = username

    def post_json(self, path: str, payload):
        import json

        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type="application/json",
        )

    def assert_json_status(self, response, status: int) -> dict:
        self.assertEqual(response.status_code, status, response.get_data(as_text=True))
        return response.get_json()


def main() -> None:
    unittest.main(verbosity=2)
