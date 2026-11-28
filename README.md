# QA Automation Portfolio

[![tests](https://github.com/Osadnigg/qa-automation-portfolio/actions/workflows/tests.yml/badge.svg)](https://github.com/Osadnigg/qa-automation-portfolio/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![pytest](https://img.shields.io/badge/pytest-8-green)
![Playwright](https://img.shields.io/badge/Playwright-UI-orange)
[![Allure Report](https://img.shields.io/badge/Allure-report-ff6b00)](https://osadnigg.github.io/qa-automation-portfolio/)
[![runner-checks](https://github.com/Osadnigg/qa-automation-portfolio/actions/workflows/runner-checks.yml/badge.svg)](https://github.com/Osadnigg/qa-automation-portfolio/actions/workflows/runner-checks.yml)

UI and API test automation in Python: **pytest + Playwright + requests**, Page Object Model, fixtures, parametrization, parallel runs, CI on every push with an **[Allure report on GitHub Pages](https://osadnigg.github.io/qa-automation-portfolio/)**, plus **QA Test Runner**, a desktop app for running and debugging the suite.

**QA documentation:** [Test plan](docs/test-plan.md) · [Test cases](docs/test-cases.md) · [Bug reports](docs/bug-reports.md) · [Runner architecture](docs/runner-architecture.md)

## QA Test Runner (desktop GUI)

![QA Test Runner](docs/media/runner-overview.png)

A PySide6 app on top of the same pytest suite. pytest runs in a separate process; a small pytest plugin streams structured events (JSON Lines), so results are exact, not parsed from console text.

- **Test explorer** from real pytest collection: folders, files, parametrized cases, presets All / Smoke / UI / API, search, custom selection
- **Live run**: progress, passed / failed / skipped counters, current test, live log; headless or headed Chromium
- **Failure inspection**: traceback per phase (setup / call / teardown), captured output, Playwright screenshot and trace (opens the Trace Viewer)
- **Stop** after the current test, or force stop of the pytest + browser process tree
- **History** of every run with its own HTML report, log and artifacts; **rerun failed** from any past run

| Failure details | Run history |
|---|---|
| ![failure](docs/media/runner-failure.png) | ![history](docs/media/runner-history.png) |

The failure screenshot uses a temporary, intentionally failing demo test; it is not part of the suite.

**Start:** double-click `launch_gui.bat` (first start installs everything), or:

```bash
pip install -r requirements.txt -r requirements-gui.txt
python -m qa_runner
```

The runner has its own 40 tests (`pytest runner_tests -o addopts=`), run on Windows and Ubuntu in the `runner-checks` workflow. Details: [docs/runner-architecture.md](docs/runner-architecture.md).

## Reporting

- **Allure** (published after every push to `main`): tests grouped by epic and feature, severity, each step of the test, API request and response bodies, a full-page screenshot when a UI test fails, trend across the last runs.
- **pytest-html**: single-file report, saved locally to `reports/report.html` and as a CI artifact.

## What is tested

**UI: [saucedemo.com](https://www.saucedemo.com)** (Playwright, Page Object)

| Area | Checks |
|---|---|
| Login | successful login; locked user, wrong password, empty fields (parametrized); direct URL without login |
| Cart | badge counter, two items in cart, removing an item |
| Sorting | name A→Z / Z→A, price low→high / high→low |
| Checkout | full end-to-end order with total check; required-field validation |

**API: [restful-booker](https://restful-booker.herokuapp.com/apidoc/index.html)** (requests)

| Area | Checks |
|---|---|
| Auth | token issued; bad credentials |
| Booking CRUD | create, get, list, full update (PUT), partial update (PATCH), delete |
| Negative | update without token → 403, delete with invalid token → 403, unknown id → 404 |

28 tests in total. Each API test creates its own booking through a fixture and deletes it afterwards, so tests are independent.

## Project structure

```
pages/            Page Objects (BasePage, Login, Inventory, Cart, Checkout)
api/              BookerClient: thin wrapper over the REST API
tests/ui/         UI tests
tests/api/        API tests
conftest.py       fixtures (logged-in user, API client, token, booking with cleanup), screenshot on failure
config.py         URLs and public demo credentials
docs/             test plan, test cases, bug reports, runner architecture, screenshots
qa_runner/        QA Test Runner desktop app (PySide6) + pytest event plugin
runner_tests/     tests of the runner itself
.github/workflows CI: parallel run on push, Allure report to GitHub Pages
run_tests.bat     one-click console runner (Windows)
launch_gui.bat    one-click QA Test Runner (Windows)
```

## Run locally

**Windows, one click:** double-click `run_tests.bat`. It sets up the environment on first run, shows a menu (all / smoke / UI / UI with browser / API), prints a clear PASSED / FAILED banner and opens the HTML report.

**Any OS, command line:**

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
python -m playwright install chromium

pytest                 # all tests, report in reports/report.html
pytest -m smoke        # critical path only
pytest -m api          # API only
pytest -m ui --headed  # UI with a visible browser
pytest -n auto         # parallel, about 2x faster
```

To view the Allure report locally, install the [Allure CLI](https://allurereport.org/docs/install/) and run `allure serve allure-results`.

## Found while testing

- **BUG-01:** `POST /auth` with bad credentials returns **200** with `{"reason": "Bad credentials"}` instead of 401.
- **BUG-02:** `DELETE /booking/{id}` returns **201 Created** instead of 200/204.

Full reports with steps, severity and priority: [docs/bug-reports.md](docs/bug-reports.md).

## Author

Mikheil Osadchuck, QA Engineer (Automation & Manual, Python) · [LinkedIn](https://linkedin.com/in/mikheil-osadchuck) · [GitHub](https://github.com/Osadnigg)
