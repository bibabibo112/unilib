# UniLib white-box tests

The test cases are split by use case:

- `test_uc01_registration.py` through `test_uc08_infrastructure.py`: 84 Python cases.
- `test_uc09_payment.js`: 16 Node.js cases for `frontend/web/payment.js`.
- `wb_env.py`: copies the application and frontend into a temporary sandbox before
  importing Flask, so test database resets cannot modify the project's databases.
- `wb_runner.py`: runs each use case separately and writes `results_wb.json`.

Run the complete suite from the repository root:

```sh
python3 -m pip install flask==2.3.3 flask-sqlalchemy==3.1.1 sqlalchemy==2.0.31 flask-cors==4.0.0 werkzeug==3.1.3
python3 whitebox_tests/wb_runner.py
```

Node.js must also be available on `PATH` for UC09. An exit code of `1` means one or
more test expectations did not match the current application; the test runner prints
every case as `PASS` or `FAIL`.
The tests are based on the handover record's expected behavior and intentionally
report existing application defects as failures rather than changing production code.

Run one Python use case independently, for example:

```sh
python3 whitebox_tests/test_uc04_borrow.py
```
