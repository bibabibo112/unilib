"""UC02 - White-box tests for POST /login."""

from wb_env import WhiteBoxTestCase, app_module, main


class LoginTests(WhiteBoxTestCase):
    def test_WB_LOGIN_01_valid_credentials_create_session(self):
        self.create_user()
        response = self.post_json("/login", {"username": "student01", "password": "123456"})
        body = self.assert_json_status(response, 200)
        self.assertEqual(body["status"], "success")
        self.assertEqual(body["username"], "student01")
        self.assertIn("user_id", body)

    def test_WB_LOGIN_02_unknown_user_is_rejected(self):
        response = self.post_json("/login", {"username": "ghost", "password": "123456"})
        self.assert_json_status(response, 401)

    def test_WB_LOGIN_03_wrong_password_is_rejected(self):
        self.create_user()
        response = self.post_json("/login", {"username": "student01", "password": "wrongpass"})
        self.assert_json_status(response, 401)

    def test_WB_LOGIN_04_empty_body_is_client_error(self):
        response = self.post_json("/login", {})
        self.assertIn(response.status_code, range(400, 500), response.get_data(as_text=True))

    def test_WB_LOGIN_05_missing_password_is_client_error(self):
        self.create_user()
        response = self.post_json("/login", {"username": "student01"})
        self.assertIn(response.status_code, range(400, 500), f"expected 4xx, got HTTP {response.status_code}")

    def test_WB_LOGIN_06_json_null_is_client_error(self):
        response = self.post_json("/login", None)
        self.assertIn(response.status_code, range(400, 500), f"expected 4xx, got HTTP {response.status_code}")


if __name__ == "__main__":
    main()
