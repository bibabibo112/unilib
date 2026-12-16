"""UC05 - White-box tests for POST /return."""

from sqlalchemy import text

from wb_env import WhiteBoxTestCase, app_module, main


class ReturnTests(WhiteBoxTestCase):
    def test_WB_RETURN_01_requires_login(self):
        self.assert_json_status(self.post_json("/return", {"book_id": 1}), 401)

    def test_WB_RETURN_02_invalid_or_missing_book_id_is_rejected(self):
        self.set_session(self.create_user())
        for payload in ({"book_id": "abc"}, {}):
            with self.subTest(payload=payload):
                self.assert_json_status(self.post_json("/return", payload), 400)

    def test_WB_RETURN_03_unborrowed_book_is_not_found(self):
        self.set_session(self.create_user())
        self.assert_json_status(self.post_json("/return", {"book_id": 1}), 400)

    def test_WB_RETURN_04_borrow_then_return_by_string_id(self):
        user_id = self.create_user()
        book_id = self.create_book()
        self.set_session(user_id)
        self.post_json("/borrow", {"book_id": book_id})
        self.assert_json_status(self.post_json("/return", {"book_id": str(book_id)}), 200)
        with app_module.app.app_context():
            record = app_module.BorrowRecord.query.one()
            self.assertTrue(record.returned)
            self.assertIsNotNone(record.return_date)
            self.assertTrue(app_module.db.session.get(app_module.Book, book_id).available)

    def test_WB_RETURN_05_other_user_cannot_return_borrowed_book(self):
        first_user = self.create_user()
        book_id = self.create_book()
        self.set_session(first_user)
        self.post_json("/borrow", {"book_id": book_id})
        second_user = self.create_user(username="student02")
        self.set_session(second_user, "student02")
        self.assert_json_status(self.post_json("/return", {"book_id": book_id}), 400)
        with app_module.app.app_context():
            self.assertFalse(app_module.BorrowRecord.query.one().returned)

    def test_WB_RETURN_06_returning_twice_fails_second_attempt(self):
        user_id = self.create_user()
        book_id = self.create_book()
        self.set_session(user_id)
        self.post_json("/borrow", {"book_id": book_id})
        self.assert_json_status(self.post_json("/return", {"book_id": book_id}), 200)
        self.assert_json_status(self.post_json("/return", {"book_id": book_id}), 400)

    def test_WB_RETURN_07_return_succeeds_if_book_row_was_deleted(self):
        user_id = self.create_user()
        book_id = self.create_book()
        self.set_session(user_id)
        self.post_json("/borrow", {"book_id": book_id})
        with app_module.app.app_context():
            app_module.db.session.execute(
                text("DELETE FROM book WHERE id = :book_id"),
                {"book_id": book_id},
            )
            app_module.db.session.commit()
        self.assert_json_status(self.post_json("/return", {"book_id": book_id}), 200)

    def test_WB_RETURN_08_fractional_book_id_is_rejected(self):
        user_id = self.create_user()
        book_id = self.create_book()
        self.set_session(user_id)
        self.post_json("/borrow", {"book_id": book_id})
        response = self.post_json("/return", {"book_id": 1.9})
        self.assertEqual(response.status_code, 400)

    def test_WB_RETURN_09_json_null_is_client_error(self):
        self.set_session(self.create_user())
        response = self.post_json("/return", None)
        self.assertIn(response.status_code, range(400, 500), f"expected 4xx, got HTTP {response.status_code}")


if __name__ == "__main__":
    main()
