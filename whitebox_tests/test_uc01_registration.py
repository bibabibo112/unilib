"""UC01 - White-box tests for POST /register."""

from wb_env import WhiteBoxTestCase, app_module, main


class RegistrationTests(WhiteBoxTestCase):
    def test_WB_REG_01_valid_registration_hashes_password(self):
        response = self.post_json("/register", {"username": "student01", "password": "123456"})
        self.assert_json_status(response, 201)
        with app_module.app.app_context():
            user = app_module.User.query.one()
            self.assertTrue(user.check_password("123456"))
            self.assertNotEqual(user.password_hash, "123456")

    def test_WB_REG_02_missing_username_is_rejected(self):
        response = self.post_json("/register", {"password": "123456"})
        self.assert_json_status(response, 400)
        with app_module.app.app_context():
            self.assertEqual(app_module.User.query.count(), 0)

    def test_WB_REG_03_empty_password_is_rejected(self):
        response = self.post_json("/register", {"username": "student01", "password": ""})
        self.assert_json_status(response, 400)
        with app_module.app.app_context():
            self.assertEqual(app_module.User.query.count(), 0)

    def test_WB_REG_04_duplicate_username_is_rejected(self):
        self.create_user()
        response = self.post_json("/register", {"username": "student01", "password": "other"})
        self.assert_json_status(response, 400)
        with app_module.app.app_context():
            self.assertEqual(app_module.User.query.count(), 1)

    def test_WB_REG_05_json_null_returns_client_error(self):
        response = self.post_json("/register", None)
        self.assertIn(response.status_code, range(400, 500), f"expected 4xx, got HTTP {response.status_code}")

    def test_WB_REG_06_non_string_password_is_rejected(self):
        response = self.post_json("/register", {"username": "student01", "password": 123456})
        self.assertIn(response.status_code, range(400, 500), f"expected 4xx, got HTTP {response.status_code}")


if __name__ == "__main__":
    main()
