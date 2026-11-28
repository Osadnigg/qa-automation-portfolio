# QA Automation Portfolio

[![tests](https://github.com/Osadnigg/qa-automation-portfolio/actions/workflows/tests.yml/badge.svg)](https://github.com/Osadnigg/qa-automation-portfolio/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![pytest](https://img.shields.io/badge/pytest-8-green)
![Playwright](https://img.shields.io/badge/Playwright-UI-orange)

UI and API test automation in Python: **pytest + Playwright + requests**, Page Object Model, fixtures, parametrization, CI on every push with an HTML report.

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
conftest.py       fixtures: logged-in user, API client, token, booking with cleanup
config.py         URLs and public demo credentials
.github/workflows CI: runs all tests on push and uploads the HTML report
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
```

## Found while testing

- `POST /auth` with bad credentials returns **200** with `{"reason": "Bad credentials"}` instead of 401. The test pins the current behavior and documents it.
- `DELETE /booking/{id}` returns **201 Created** instead of 200/204.

## Author

Mikheil Osadchuck, QA Engineer (Automation & Manual, Python) · [LinkedIn](https://linkedin.com/in/mikheil-osadchuck) · [GitHub](https://github.com/Osadnigg)
