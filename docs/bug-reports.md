# Bug Reports

Found while automating restful-booker. Both are known behaviors of the public demo, so the tests pin the current behavior and point here instead of failing every run.

---

## BUG-01: `POST /auth` returns 200 OK for invalid credentials

| Field | Value |
|---|---|
| Component | API / Auth |
| Environment | https://restful-booker.herokuapp.com, any client |
| Severity | Major: clients that check only the status code treat a failed login as success |
| Priority | Medium: documented demo quirk, workaround exists |
| Test | `tests/api/test_auth.py::test_auth_bad_credentials` |

**Steps to reproduce**

1. Send `POST /auth` with body `{"username": "admin", "password": "wrong"}` and `Content-Type: application/json`.

**Expected result:** `401 Unauthorized` (or `400`), error body.

**Actual result:** `200 OK`, body `{"reason": "Bad credentials"}`, no token.

**Impact:** error handling has to parse the body instead of relying on HTTP semantics; monitoring counts failed logins as successful requests.

---

## BUG-02: `DELETE /booking/{id}` returns 201 Created

| Field | Value |
|---|---|
| Component | API / Booking |
| Environment | https://restful-booker.herokuapp.com |
| Severity | Minor: the operation works, only the status code is wrong |
| Priority | Low |
| Test | `tests/api/test_booking.py::test_delete_booking` |

**Steps to reproduce**

1. Get a token via `POST /auth`.
2. Create a booking via `POST /booking`, note `bookingid`.
3. Send `DELETE /booking/{bookingid}` with header `Cookie: token=<token>`.

**Expected result:** `204 No Content` or `200 OK`.

**Actual result:** `201 Created`, body `Created`. A following `GET /booking/{bookingid}` correctly returns `404`.

**Impact:** generic clients may log a successful delete as a resource creation; contract tests against the OpenAPI convention fail.
