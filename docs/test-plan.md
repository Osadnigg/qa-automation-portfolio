# Test Plan

## 1. Scope

| System under test | Type | In scope | Out of scope |
|---|---|---|---|
| [saucedemo.com](https://www.saucedemo.com) | Web UI | login, product list, sorting, cart, checkout | visual layout, performance, other browsers than Chromium, `problem_user` / `glitch_user` flows |
| [restful-booker](https://restful-booker.herokuapp.com/apidoc/index.html) | REST API | auth, booking CRUD, access control, error codes | load testing, schema fuzzing, `/ping` health check |

## 2. Approach

- **Levels:** UI end-to-end (Playwright) and API (requests). No access to source code, so black-box only.
- **Techniques:** equivalence partitioning and negative testing (login errors, required checkout fields), state transition (cart add / remove), positive CRUD flow, access-control checks (no token, invalid token).
- **Design:** Page Object Model for UI, a thin API client for API, fixtures for setup and cleanup, parametrization for data variants.
- **Independence:** each API test creates its own booking and deletes it; each UI test gets a fresh browser context.

## 3. Test types and priority

| Marker | Purpose | When to run |
|---|---|---|
| `smoke` | critical path: login, add to cart, checkout, auth, create booking | every commit, before anything else |
| `ui` | full UI regression | every push (CI) |
| `api` | full API regression | every push (CI) |

Severity in Allure: smoke tests are **critical**, the rest are **normal**.

## 4. Environment

- Python 3.12, pytest 8, Playwright Chromium (headless in CI, headed locally on demand)
- CI: GitHub Actions on Ubuntu, parallel run with `pytest-xdist`
- Test data: public demo accounts (`standard_user`, `locked_out_user`, API `admin`)

## 5. Entry / exit criteria

- **Entry:** both public demo services respond; dependencies install cleanly.
- **Exit:** all smoke tests pass; any regression failure has a bug report or a documented known issue.

## 6. Reporting

- **Allure** report on GitHub Pages: steps, request/response bodies, screenshot on UI failure, trend across runs.
- **pytest-html** report as a CI artifact and locally in `reports/report.html`.
- Bugs and quirks: [bug-reports.md](bug-reports.md).

## 7. Risks

| Risk | Mitigation |
|---|---|
| Public demo services are down or slow | 30 s request timeout; failures are easy to tell apart from assertion failures in the report |
| Shared restful-booker data changes between tests | tests only touch bookings they created |
| Flaky UI timing | Playwright auto-waiting `expect` instead of sleeps |
