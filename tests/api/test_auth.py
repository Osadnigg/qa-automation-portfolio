import allure
import pytest

from config import API_PASSWORD, API_USER

pytestmark = [pytest.mark.api, allure.epic("API"), allure.feature("Auth")]


@pytest.mark.smoke
@allure.severity(allure.severity_level.CRITICAL)
def test_auth_returns_token(api):
    response = api.auth(API_USER, API_PASSWORD)

    assert response.status_code == 200
    assert response.json()["token"]


def test_auth_bad_credentials(api):
    response = api.auth(API_USER, "wrong")

    # restful-booker answers 200 with a reason instead of 401: a known quirk worth a bug report
    assert response.status_code == 200
    assert response.json() == {"reason": "Bad credentials"}
