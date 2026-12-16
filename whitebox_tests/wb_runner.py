"""Run all white-box tests and write a machine-readable per-use-case report."""

from __future__ import annotations

import contextlib
import importlib
import io
import json
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PYTHON_SUITES = [
    ("UC01 - Đăng ký tài khoản", "test_uc01_registration"),
    ("UC02 - Đăng nhập", "test_uc02_login"),
    ("UC03 - Quản lý phiên", "test_uc03_session"),
    ("UC04 - Mượn sách", "test_uc04_borrow"),
    ("UC05 - Trả sách", "test_uc05_return"),
    ("UC06 - Xem sách đang mượn", "test_uc06_borrowed_books"),
    ("UC07 - Chatbot và FAQ", "test_uc07_chat_faq"),
    ("UC08 - Hạ tầng", "test_uc08_infrastructure"),
]


def _failure_message(entries: list[tuple[unittest.TestCase, str]]) -> list[dict]:
    return [
        {
            "test": test.id().rsplit(".", 1)[-1],
            "message": detail.strip().splitlines()[-1] if detail.strip() else "test failed",
        }
        for test, detail in entries
    ]


class CaseResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.case_results = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.case_results.append(
            {"test": test.id().rsplit(".", 1)[-1].removeprefix("test_"), "status": "PASS"}
        )

    def addFailure(self, test, err):
        super().addFailure(test, err)
        detail = self._exc_info_to_string(err, test)
        self.case_results.append(
            {
                "test": test.id().rsplit(".", 1)[-1].removeprefix("test_"),
                "status": "FAIL",
                "message": detail.strip().splitlines()[-1],
            }
        )

    def addError(self, test, err):
        super().addError(test, err)
        detail = self._exc_info_to_string(err, test)
        self.case_results.append(
            {
                "test": test.id().rsplit(".", 1)[-1].removeprefix("test_"),
                "status": "ERROR",
                "message": detail.strip().splitlines()[-1],
            }
        )


def _run_python_suite(label: str, module_name: str) -> dict:
    module = importlib.import_module(module_name)
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        result = unittest.TextTestRunner(
            stream=output, verbosity=0, resultclass=CaseResult
        ).run(suite)
    failures = _failure_message(result.failures)
    failures.extend(_failure_message(result.errors))
    return {
        "name": label,
        "total": result.testsRun,
        "passed": result.testsRun - len(failures),
        "failed": len(failures),
        "failures": failures,
        "cases": result.case_results,
    }


def _run_javascript_suite() -> dict:
    process = subprocess.run(
        ["node", str(HERE / "test_uc09_payment.js")],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if process.returncode not in (0, 1):
        raise RuntimeError(f"Node test runner could not complete:\n{process.stderr}")
    try:
        result = json.loads(process.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError(
            f"Node test runner returned invalid output:\n{process.stdout}\n{process.stderr}"
        ) from error
    return {
        "name": "UC09 - Thanh toán tiền cọc",
        "total": result["total"],
        "passed": result["passed"],
        "failed": result["failed"],
        "failures": [
            {"test": case["id"], "message": case["actual"]}
            for case in result["cases"]
            if not case["passed"]
        ],
        "cases": result["cases"],
    }


def main() -> int:
    sys.path.insert(0, str(HERE))
    use_cases = [_run_python_suite(label, module) for label, module in PYTHON_SUITES]
    use_cases.append(_run_javascript_suite())

    total = sum(item["total"] for item in use_cases)
    passed = sum(item["passed"] for item in use_cases)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "use_cases": use_cases,
    }
    (HERE / "results_wb.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("UniLib - kiểm thử hộp trắng")
    for use_case in use_cases:
        print(
            f"{use_case['name']}: {use_case['passed']}/{use_case['total']} Pass, "
            f"{use_case['failed']} Fail"
        )
        for case in use_case.get("cases", []):
            if "passed" in case:
                status = "PASS" if case["passed"] else "FAIL"
                identifier = case["id"]
            else:
                status = case["status"]
                identifier = case["test"].removeprefix("test_")
            print(f"  {status} {identifier}")
            if status != "PASS":
                print(f"    {case.get('message', case.get('actual', 'test failed'))}")
    print(
        f"Tổng: {passed}/{total} Pass, {total - passed} Fail. "
        f"Báo cáo: {HERE / 'results_wb.json'}"
    )
    return 1 if passed != total else 0


if __name__ == "__main__":
    raise SystemExit(main())
