# Test Cases

Manual test cases written first, then automated. The **Automated** column links each case to its test.

## UI: saucedemo.com

| ID | Title | Preconditions | Steps | Expected result | Priority | Automated |
|---|---|---|---|---|---|---|
| UI-01 | Successful login | Login page open | 1. Enter `standard_user` / `secret_sauce` 2. Click Login | Products page opens, title "Products" | High | `test_login_success` |
| UI-02 | Locked user cannot log in | Login page open | 1. Enter `locked_out_user` / valid password 2. Click Login | Error "Sorry, this user has been locked out." | High | `test_login_errors[locked_user]` |
| UI-03 | Wrong password | Login page open | 1. Enter valid user and wrong password 2. Click Login | Error "Username and password do not match…" | High | `test_login_errors[wrong_password]` |
| UI-04 | Empty username | Login page open | 1. Leave username empty 2. Click Login | Error "Username is required" | Medium | `test_login_errors[empty_username]` |
| UI-05 | Empty password | Login page open | 1. Leave password empty 2. Click Login | Error "Password is required" | Medium | `test_login_errors[empty_password]` |
| UI-06 | Protected page without login | Not logged in | 1. Open `/inventory.html` directly | Redirect to login with access error | High | `test_inventory_requires_login` |
| UI-07 | Add item updates cart badge | Logged in | 1. Click "Add to cart" on Backpack | Cart badge shows 1 | High | `test_add_item_updates_badge` |
| UI-08 | Two items in cart | Logged in | 1. Add Backpack 2. Add Bike Light 3. Open cart | Both items listed | Medium | `test_add_two_items_shows_both_in_cart` |
| UI-09 | Remove item | Backpack in cart | 1. Click "Remove" | Badge disappears | Medium | `test_remove_item_clears_badge` |
| UI-10 | Sort by name / price | Logged in | 1. Choose each sort option | List is ordered A→Z, Z→A, low→high, high→low | Medium | `test_sorting[*]` |
| UI-11 | Checkout end to end | Backpack in cart | 1. Checkout 2. Fill name and postal code 3. Continue 4. Finish | Total $32.39, "Thank you for your order!" | High | `test_checkout_end_to_end` |
| UI-12 | Checkout required fields | On checkout step one | 1. Leave one field empty 2. Continue | Matching "… is required" error | Medium | `test_checkout_required_fields[*]` |

## API: restful-booker

| ID | Title | Request | Expected result | Priority | Automated |
|---|---|---|---|---|---|
| API-01 | Get auth token | `POST /auth` valid credentials | 200, non-empty `token` | High | `test_auth_returns_token` |
| API-02 | Bad credentials | `POST /auth` wrong password | No token returned (see BUG-01) | Medium | `test_auth_bad_credentials` |
| API-03 | Create booking | `POST /booking` valid body | 200, `bookingid` int, body echoed | High | `test_create_booking` |
| API-04 | Get booking | `GET /booking/{id}` | 200, same data as created | High | `test_get_booking` |
| API-05 | Booking in list | `GET /booking` | created id present | Medium | `test_booking_appears_in_list` |
| API-06 | Full update | `PUT /booking/{id}` with token | 200, updated fields | High | `test_update_booking` |
| API-07 | Partial update | `PATCH /booking/{id}` with token | 200, only changed field differs | Medium | `test_partial_update_booking` |
| API-08 | Delete booking | `DELETE /booking/{id}` with token, then `GET` | delete succeeds (see BUG-02), then 404 | High | `test_delete_booking` |
| API-09 | Update without token | `PUT` without cookie | 403 Forbidden | High | `test_update_without_token_is_forbidden` |
| API-10 | Delete with invalid token | `DELETE` with `token=invalid` | 403 Forbidden | High | `test_delete_with_invalid_token_is_forbidden` |
| API-11 | Unknown booking | `GET /booking/999999999` | 404 Not Found | Medium | `test_get_nonexistent_booking` |
