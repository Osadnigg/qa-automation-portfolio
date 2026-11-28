import allure
import pytest

pytestmark = [pytest.mark.api, allure.epic("API"), allure.feature("Booking")]


@pytest.mark.smoke
@allure.severity(allure.severity_level.CRITICAL)
def test_create_booking(api, token, booking_payload):
    response = api.create(booking_payload)

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["bookingid"], int)
    assert body["booking"] == booking_payload

    api.delete(body["bookingid"], token)


def test_get_booking(api, booking, booking_payload):
    response = api.get(booking)

    assert response.status_code == 200
    assert response.json() == booking_payload


def test_booking_appears_in_list(api, booking):
    response = api.list_ids()

    assert response.status_code == 200
    assert booking in [item["bookingid"] for item in response.json()]


def test_update_booking(api, token, booking, booking_payload):
    updated = {**booking_payload, "firstname": "Updated", "totalprice": 300}

    response = api.update(booking, updated, token)

    assert response.status_code == 200
    assert response.json() == updated


def test_partial_update_booking(api, token, booking):
    response = api.patch(booking, {"additionalneeds": "Late checkout"}, token)

    assert response.status_code == 200
    assert response.json()["additionalneeds"] == "Late checkout"


def test_delete_booking(api, token, booking_payload):
    booking_id = api.create(booking_payload).json()["bookingid"]

    assert api.delete(booking_id, token).status_code == 201
    assert api.get(booking_id).status_code == 404


# ---------- negative ----------

def test_update_without_token_is_forbidden(api, booking, booking_payload):
    response = api.update(booking, booking_payload)

    assert response.status_code == 403


def test_delete_with_invalid_token_is_forbidden(api, booking):
    response = api.delete(booking, token="invalid")

    assert response.status_code == 403


def test_get_nonexistent_booking(api):
    assert api.get(999_999_999).status_code == 404
