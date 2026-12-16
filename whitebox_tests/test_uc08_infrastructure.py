"""UC08 - White-box tests for CORS, static routes, and startup."""

import runpy
from unittest.mock import patch

from flask.app import Flask
from wb_env import SANDBOX_BACKEND, WhiteBoxTestCase, main


class InfrastructureTests(WhiteBoxTestCase):
    def test_WB_INFRA_01_allowed_origin_has_cors_headers(self):
        response = self.client.get("/", headers={"Origin": "http://localhost:3000"})
        self.assertEqual(
            response.headers.get("Access-Control-Allow-Origin"), "http://localhost:3000"
        )
        self.assertEqual(response.headers.get("Access-Control-Allow-Credentials"), "true")

    def test_WB_INFRA_02_missing_origin_has_no_allow_origin(self):
        response = self.client.get("/")
        self.assertIsNone(response.headers.get("Access-Control-Allow-Origin"))

    def test_WB_INFRA_03_untrusted_origin_is_not_reflected(self):
        response = self.client.get("/", headers={"Origin": "http://evil.example"})
        self.assertIsNone(response.headers.get("Access-Control-Allow-Origin"))

    def test_WB_INFRA_04_options_preflight_routes_return_200(self):
        self.assertEqual(self.client.options("/").status_code, 200)
        self.assertEqual(self.client.options("/borrow").status_code, 200)

    def test_WB_INFRA_05_root_serves_signup_page(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"<!DOCTYPE html>", response.data)

    def test_WB_INFRA_06_static_file_and_missing_file_status(self):
        self.assertEqual(self.client.get("/SignUp_LogIn_Form.css").status_code, 200)
        self.assertEqual(self.client.get("/khong-co.js").status_code, 404)

    def test_WB_INFRA_07_path_traversal_does_not_expose_backend_source(self):
        for path in ("/../backend/app.py", "/%2e%2e/backend/app.py"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 404)
                self.assertNotIn(b"super_secret_key", response.data)

    def test_WB_INFRA_08_main_block_runs_on_expected_interface(self):
        with patch.object(Flask, "run") as run:
            runpy.run_path(str(SANDBOX_BACKEND / "app.py"), run_name="__main__")
        run.assert_called_once_with(host="0.0.0.0", port=3000, debug=True)


if __name__ == "__main__":
    main()
