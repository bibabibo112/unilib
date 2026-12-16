"""UC04 - White-box tests for POST /borrow."""

from wb_env import WhiteBoxTestCase, app_module, main


class BorrowTests(WhiteBoxTestCase):
    def test_WB_BORROW_01_requires_login(self):
        self.assert_json_status(self.post_json("/borrow", {"book_id": 1}), 401)

    def test_WB_BORROW_02_borrow_available_book_by_id(self):
        user_id = self.create_user()
        book_id = self.create_book()
        self.set_session(user_id)
        self.assert_json_status(self.post_json("/borrow", {"book_id": book_id}), 200)
        with app_module.app.app_context():
            self.assertFalse(app_module.db.session.get(app_module.Book, book_id).available)
            self.assertEqual(app_module.BorrowRecord.query.count(), 1)

    def test_WB_BORROW_03_unknown_book_id_is_rejected(self):
        self.set_session(self.create_user())
        self.assert_json_status(self.post_json("/borrow", {"book_id": 999}), 400)

    def test_WB_BORROW_04_unavailable_book_id_is_rejected(self):
        self.set_session(self.create_user())
        book_id = self.create_book(available=False)
        self.assert_json_status(self.post_json("/borrow", {"book_id": book_id}), 400)

    def test_WB_BORROW_05_missing_title_is_rejected(self):
        self.set_session(self.create_user())
        self.assert_json_status(self.post_json("/borrow", {"author": "Guido"}), 400)

    def test_WB_BORROW_06_missing_author_is_rejected(self):
        self.set_session(self.create_user())
        self.assert_json_status(self.post_json("/borrow", {"title": "Python"}), 400)

    def test_WB_BORROW_07_unknown_title_creates_book_and_record(self):
        user_id = self.create_user()
        self.set_session(user_id)
        response = self.post_json(
            "/borrow", {"title": "New Book", "author": "New Author", "isbn": "new-1"}
        )
        self.assert_json_status(response, 200)
        with app_module.app.app_context():
            self.assertEqual(app_module.Book.query.count(), 1)
            self.assertEqual(app_module.BorrowRecord.query.count(), 1)
            self.assertFalse(app_module.Book.query.one().available)

    def test_WB_BORROW_08_reuses_existing_book_by_isbn(self):
        user_id = self.create_user()
        book_id = self.create_book(isbn="isbn-1")
        self.set_session(user_id)
        self.post_json("/borrow", {"book_id": book_id})
        self.post_json("/return", {"book_id": book_id})
        self.assert_json_status(
            self.post_json(
                "/borrow", {"title": "Different title", "author": "Different author", "isbn": "isbn-1"}
            ),
            200,
        )
        with app_module.app.app_context():
            self.assertEqual(app_module.Book.query.count(), 1)

    def test_WB_BORROW_09_reuses_existing_book_by_title_and_author(self):
        user_id = self.create_user()
        book_id = self.create_book()
        self.set_session(user_id)
        self.post_json("/borrow", {"book_id": book_id})
        self.post_json("/return", {"book_id": book_id})
        self.assert_json_status(
            self.post_json(
                "/borrow",
                {"title": "Python Programming", "author": "Guido", "isbn": ""},
            ),
            200,
        )
        with app_module.app.app_context():
            self.assertEqual(app_module.Book.query.count(), 1)

    def test_WB_BORROW_10_another_user_cannot_borrow_unavailable_book(self):
        first_user = self.create_user()
        book_id = self.create_book()
        self.set_session(first_user)
        self.post_json("/borrow", {"book_id": book_id})
        second_user = self.create_user(username="student02")
        self.set_session(second_user, "student02")
        response = self.post_json(
            "/borrow", {"title": "Python Programming", "author": "Guido"}
        )
        self.assert_json_status(response, 400)
        self.assertEqual(response.get_json()["message"], "Sách đang được mượn")

    def test_WB_BORROW_11_same_user_gets_duplicate_borrow_message(self):
        user_id = self.create_user()
        book_id = self.create_book()
        self.set_session(user_id)
        self.post_json("/borrow", {"book_id": book_id})
        response = self.post_json("/borrow", {"book_id": book_id})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json()["message"],
            "Bạn đã mượn sách này rồi!",
            f"got {response.get_json()['message']!r}",
        )

    def test_WB_BORROW_12_existing_record_is_detected_if_book_marked_available(self):
        user_id = self.create_user()
        book_id = self.create_book()
        self.set_session(user_id)
        self.post_json("/borrow", {"book_id": book_id})
        with app_module.app.app_context():
            app_module.db.session.get(app_module.Book, book_id).available = True
            app_module.db.session.commit()
        response = self.post_json("/borrow", {"book_id": book_id})
        self.assertEqual(response.get_json()["message"], "Bạn đã mượn sách này rồi!")
        with app_module.app.app_context():
            self.assertEqual(app_module.BorrowRecord.query.count(), 1)

    def test_WB_BORROW_13_fourth_active_borrow_is_rejected(self):
        user_id = self.create_user()
        self.set_session(user_id)
        responses = []
        for index in range(4):
            responses.append(
                self.post_json(
                    "/borrow",
                    {"title": f"Book {index}", "author": f"Author {index}"},
                )
            )
        self.assertEqual(
            [r.status_code for r in responses],
            [200, 200, 200, 400],
            f"actual statuses: {[r.status_code for r in responses]}",
        )

    def test_WB_BORROW_14_zero_book_id_does_not_create_record(self):
        self.set_session(self.create_user())
        response = self.post_json("/borrow", {"book_id": 0})
        self.assert_json_status(response, 400)
        with app_module.app.app_context():
            self.assertEqual(app_module.BorrowRecord.query.count(), 0)

    def test_WB_BORROW_15_json_null_is_client_error(self):
        self.set_session(self.create_user())
        response = self.post_json("/borrow", None)
        self.assertIn(response.status_code, range(400, 500), f"expected 4xx, got HTTP {response.status_code}")


if __name__ == "__main__":
    main()
