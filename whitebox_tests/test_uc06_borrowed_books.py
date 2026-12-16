"""UC06 - White-box tests for borrowed-book count and listing."""

from wb_env import WhiteBoxTestCase, app_module, main


class BorrowedBooksTests(WhiteBoxTestCase):
    def test_WB_LIST_01_count_without_login_is_zero(self):
        body = self.assert_json_status(self.client.get("/api/user/borrowed-count"), 200)
        self.assertEqual(body["count"], 0)

    def test_WB_LIST_02_count_tracks_unreturned_records(self):
        user_id = self.create_user()
        book_ids = [self.create_book(title=f"Book {i}") for i in range(2)]
        self.set_session(user_id)
        for book_id in book_ids:
            self.post_json("/borrow", {"book_id": book_id})
        self.assertEqual(
            self.client.get("/api/user/borrowed-count").get_json()["count"], 2
        )
        self.post_json("/return", {"book_id": book_ids[0]})
        self.assertEqual(
            self.client.get("/api/user/borrowed-count").get_json()["count"], 1
        )

    def test_WB_LIST_03_book_list_requires_login(self):
        self.assert_json_status(self.client.get("/api/user/borrowed-books"), 401)

    def test_WB_LIST_04_empty_book_list_has_no_loop_items(self):
        self.set_session(self.create_user())
        body = self.assert_json_status(self.client.get("/api/user/borrowed-books"), 200)
        self.assertEqual(body["books"], [])

    def test_WB_LIST_05_multiple_records_include_all_fields_and_iso_dates(self):
        user_id = self.create_user()
        book_ids = [
            self.create_book(title="Book A", author="Author A"),
            self.create_book(title="Book B", author="Author B"),
        ]
        self.set_session(user_id)
        for book_id in book_ids:
            self.post_json("/borrow", {"book_id": book_id})
        books = self.client.get("/api/user/borrowed-books").get_json()["books"]
        self.assertEqual(len(books), 2)
        required = {"book_id", "title", "author", "image", "borrow_date", "borrow_id"}
        for book in books:
            self.assertTrue(required.issubset(book))
            self.assertIn("T", book["borrow_date"])

    def test_WB_LIST_06_list_filters_returned_and_other_users_records(self):
        first_user = self.create_user()
        first_book = self.create_book(title="Returned")
        self.set_session(first_user)
        self.post_json("/borrow", {"book_id": first_book})
        self.post_json("/return", {"book_id": first_book})
        second_book = self.create_book(title="Other user's book")
        second_user = self.create_user(username="student02")
        self.set_session(second_user, "student02")
        self.post_json("/borrow", {"book_id": second_book})
        self.set_session(first_user)
        books = self.client.get("/api/user/borrowed-books").get_json()["books"]
        self.assertEqual(books, [])
        with app_module.app.app_context():
            self.assertEqual(app_module.BorrowRecord.query.count(), 2)


if __name__ == "__main__":
    main()
