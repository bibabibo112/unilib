"""UC03 - White-box tests for logout and session checks."""

from wb_env import WhiteBoxTestCase, main


class SessionTests(WhiteBoxTestCase):
    def test_WB_SESS_01_check_auth_without_session(self):
        self.assert_json_status(self.client.get("/check-auth"), 401)

    def test_WB_SESS_02_check_auth_with_session(self):
        user_id = self.create_user()
        self.set_session(user_id)
        body = self.assert_json_status(self.client.get("/check-auth"), 200)
        self.assertEqual((body["user_id"], body["username"]), (user_id, "student01"))

    def test_WB_SESS_03_logout_clears_session(self):
        self.set_session(self.create_user())
        self.assert_json_status(self.client.post("/logout"), 200)
        self.assert_json_status(self.client.get("/check-auth"), 401)

    def test_WB_SESS_04_logout_is_idempotent(self):
        body = self.assert_json_status(self.client.post("/logout"), 200)
        self.assertEqual(body["status"], "success")

    def test_WB_SESS_05_missing_session_username_uses_empty_default(self):
        user_id = self.create_user()
        with self.client.session_transaction() as session:
            session["user_id"] = user_id
        body = self.assert_json_status(self.client.get("/check-auth"), 200)
        self.assertEqual(body["username"], "")


if __name__ == "__main__":
    main()
