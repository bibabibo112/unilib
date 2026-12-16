"""UC07 - White-box tests for the chat API and FAQ service."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path
from unittest.mock import patch

from wb_env import (
    SANDBOX_BACKEND,
    WhiteBoxTestCase,
    app_module,
    faq_module,
    main,
)

DEFAULT_FAQ = [
    {"question": "mượn sách", "answer": "Tìm sách và bấm Mượn sách."},
    {"question": "trả sách", "answer": "Vào mục Đã mượn, bấm Trả."},
    {"question": "thời gian mượn", "answer": "30 ngày."},
]


class ChatFaqTests(WhiteBoxTestCase):
    def setUp(self):
        super().setUp()
        self.original_faq = faq_module.FAQ_DATA
        faq_module.FAQ_DATA = list(DEFAULT_FAQ)
        self.addCleanup(setattr, faq_module, "FAQ_DATA", self.original_faq)

    def test_WB_CHAT_01_empty_whitespace_and_missing_message(self):
        for payload in ({"message": ""}, {"message": " "}, {}):
            with self.subTest(payload=payload):
                self.assert_json_status(self.post_json("/chat", payload), 400)

    def test_WB_CHAT_02_greetings_are_recognized_case_insensitively(self):
        for message in ("xin chào", " HELLO ", "Hi"):
            with self.subTest(message=message):
                body = self.post_json("/chat", {"message": message}).get_json()
                self.assertEqual(body["source"], "greeting")
                self.assertEqual(body["confidence"], 1.0)

    def test_WB_CHAT_03_greeting_inside_longer_sentence_is_not_exact_match(self):
        body = self.post_json("/chat", {"message": "xin chào bạn"}).get_json()
        self.assertNotEqual(body["source"], "greeting")

    def test_WB_CHAT_04_exact_default_faq_question_is_answered(self):
        body = self.post_json("/chat", {"message": "mượn sách"}).get_json()
        self.assertEqual(body["source"], "local")
        self.assertEqual(body["reply"], DEFAULT_FAQ[0]["answer"])
        self.assertGreaterEqual(body["confidence"], 0.30)

    def test_WB_CHAT_05_unrelated_message_uses_fallback(self):
        body = self.post_json("/chat", {"message": "zzzz qqqq"}).get_json()
        self.assertEqual(body["source"], "none")
        self.assertLess(body["confidence"], 0.30)

    def test_WB_CHAT_06_weather_question_does_not_match_faq(self):
        body = self.post_json(
            "/chat", {"message": "thời tiết ngày mai ở Hà Nội"}
        ).get_json()
        self.assertEqual(body["source"], "none")

    def test_WB_CHAT_07_answer_and_threshold_conditions_mcdc(self):
        cases = [
            ("A", 0.30, "local"),
            ("A", 0.2999, "none"),
            (None, 0.9, "none"),
            ("A", 0.0, "none"),
        ]
        for answer, score, expected_source in cases:
            with self.subTest(answer=answer, score=score):
                with patch.object(app_module, "find_best_answer", return_value=(answer, score)):
                    body = self.post_json("/chat", {"message": "test"}).get_json()
                self.assertEqual(body["source"], expected_source)

    def test_WB_CHAT_08_non_json_text_returns_client_error(self):
        response = self.client.post("/chat", data="abc", content_type="text/plain")
        self.assertIn(response.status_code, range(400, 500))

    def test_WB_CHAT_09_numeric_message_returns_client_error(self):
        response = self.post_json("/chat", {"message": 123})
        self.assertIn(response.status_code, range(400, 500), f"expected 4xx, got HTTP {response.status_code}")

    def test_WB_CHAT_10_null_message_returns_client_error(self):
        response = self.post_json("/chat", {"message": None})
        self.assertIn(response.status_code, range(400, 500), f"expected 4xx, got HTTP {response.status_code}")

    def test_WB_CHAT_11_large_message_completes_quickly(self):
        started = time.perf_counter()
        response = self.post_json("/chat", {"message": "a b " * 5000})
        elapsed = time.perf_counter() - started
        self.assertEqual(response.status_code, 200)
        self.assertLess(elapsed, 2.0, f"request took {elapsed:.3f}s")

    def test_WB_CHAT_12_health_check(self):
        body = self.assert_json_status(self.client.get("/health"), 200)
        self.assertEqual(body, {"status": "ok"})

    def test_WB_FAQ_01_normalize_case_punctuation_and_spaces(self):
        self.assertEqual(faq_module.normalize(" MƯỢN Sách!!! ?? "), "mượn sách")

    def test_WB_FAQ_02_normalize_combining_unicode_to_same_text(self):
        nfd_text = unicodedata.normalize("NFD", "mượn sách")
        self.assertEqual(faq_module.normalize(nfd_text), "mượn sách")

    def test_WB_FAQ_03_empty_symbols_and_duplicate_tokens(self):
        self.assertEqual(faq_module.normalize(""), "")
        self.assertEqual(faq_module.normalize("!!!"), "")
        self.assertEqual(faq_module.tokens("a a b"), {"a", "b"})

    def test_WB_FAQ_04_token_overlap_empty_and_jaccard_paths(self):
        values = (
            faq_module.token_overlap("", "a"),
            faq_module.token_overlap("a", ""),
            faq_module.token_overlap("a b", "a b"),
            faq_module.token_overlap("a b", "b c"),
        )
        self.assertEqual(values, (0.0, 0.0, 1.0, 1 / 3))

    def test_WB_FAQ_05_character_similarity_identical_and_different(self):
        self.assertEqual(faq_module.char_similarity("mượn sách", "MƯỢN SÁCH"), 1.0)
        self.assertEqual(faq_module.char_similarity("abc", "xyz"), 0.0)

    def test_WB_FAQ_06_combined_similarity_bonus_and_cap(self):
        self.assertEqual(faq_module.combined_similarity("mượn sách", "mượn sách"), 1.0)
        score = faq_module.combined_similarity("sách", "mượn sách")
        self.assertAlmostEqual(score, 0.7192, places=3)
        self.assertEqual(faq_module.combined_similarity("abc", "xyz"), 0.0)

    def test_WB_FAQ_07_empty_faq_has_no_answer(self):
        faq_module.FAQ_DATA = []
        self.assertEqual(faq_module.find_best_answer("mượn sách"), (None, 0.0))

    def test_WB_FAQ_08_threshold_equal_and_above_boundary(self):
        faq_module.FAQ_DATA = [DEFAULT_FAQ[0]]
        score = faq_module.combined_similarity("mượn sách", "mượn sách")
        self.assertEqual(faq_module.find_best_answer("mượn sách", score)[0], DEFAULT_FAQ[0]["answer"])
        self.assertEqual(faq_module.find_best_answer("mượn sách", score + 0.01), (None, 0.0))

    def test_WB_FAQ_09_tied_questions_keep_first_answer(self):
        faq_module.FAQ_DATA = [
            {"question": "mượn sách", "answer": "đầu"},
            {"question": "mượn sách", "answer": "sau"},
        ]
        self.assertEqual(faq_module.find_best_answer("mượn sách")[0], "đầu")

    def test_WB_FAQ_10_malformed_faq_item_does_not_raise(self):
        faq_module.FAQ_DATA = [{"q": "x", "answer": "y"}]
        try:
            result = faq_module.find_best_answer("x")
        except (KeyError, TypeError) as error:
            self.fail(f"malformed FAQ raised {type(error).__name__}: {error}")
        self.assertEqual(result, (None, 0.0))

    def test_WB_FAQ_11_missing_file_uses_defaults(self):
        with patch.object(faq_module, "DATA_PATH", "/path/that/does/not/exist/faq.json"):
            self.assertEqual(len(faq_module.load_faq()), 3)

    def test_WB_FAQ_12_valid_utf8_file_is_loaded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "faq.json"
            expected = [{"question": "giờ mở cửa", "answer": "8h-17h"}]
            path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
            with patch.object(faq_module, "DATA_PATH", str(path)):
                self.assertEqual(faq_module.load_faq(), expected)

    def test_WB_FAQ_13_invalid_json_uses_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "faq.json"
            path.write_text("{", encoding="utf-8")
            with patch.object(faq_module, "DATA_PATH", str(path)):
                self.assertEqual(len(faq_module.load_faq()), 3)

    def test_WB_FAQ_14_invalid_utf8_uses_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "faq.json"
            path.write_bytes(b"\xff\xfe")
            with patch.object(faq_module, "DATA_PATH", str(path)):
                self.assertEqual(len(faq_module.load_faq()), 3)

    def test_WB_FAQ_15_json_object_with_invalid_schema_uses_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "faq.json"
            path.write_text('{"mượn sách":"..."}', encoding="utf-8")
            with patch.object(faq_module, "DATA_PATH", str(path)):
                loaded = faq_module.load_faq()
        self.assertIsInstance(loaded, list)
        self.assertEqual(len(loaded), 3)

    def test_WB_FAQ_16_running_faq_service_as_script(self):
        result = subprocess.run(
            [sys.executable, str(SANDBOX_BACKEND / "faq_service.py")],
            cwd=SANDBOX_BACKEND,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Số câu hỏi đã tải", result.stdout)

    def test_WB_FAQ_17_app_fallback_when_faq_import_fails(self):
        import builtins
        import runpy

        real_import = builtins.__import__

        def block_faq(name, *args, **kwargs):
            if name == "faq_service":
                raise ImportError("forced for white-box fallback test")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=block_faq):
            namespace = runpy.run_path(
                str(SANDBOX_BACKEND / "app.py"), run_name="wb_app_fallback"
            )
        self.assertEqual(
            namespace["find_best_answer"]("mượn sách"),
            ("Tìm sách và bấm nút Mượn sách.", 1.0),
        )
        self.assertEqual(
            namespace["find_best_answer"]("câu hỏi lạ"),
            ("Xin lỗi, tôi chưa hiểu câu hỏi.", 0.0),
        )


if __name__ == "__main__":
    main()
