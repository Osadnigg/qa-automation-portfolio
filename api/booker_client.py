import json

import allure
import requests

from config import API_BASE_URL as BASE_URL


class BookerClient:
    """Thin wrapper over the restful-booker API. Every call is an Allure step with request/response attached."""

    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json", "Accept": "application/json"})

    def auth(self, username: str, password: str) -> requests.Response:
        return self._send("POST", "/auth", json={"username": username, "password": password})

    def get_token(self, username: str, password: str) -> str:
        return self.auth(username, password).json()["token"]

    def create(self, booking: dict) -> requests.Response:
        return self._send("POST", "/booking", json=booking)

    def get(self, booking_id: int) -> requests.Response:
        return self._send("GET", f"/booking/{booking_id}")

    def list_ids(self, **filters) -> requests.Response:
        return self._send("GET", "/booking", params=filters)

    def update(self, booking_id: int, booking: dict, token: str | None = None) -> requests.Response:
        return self._send("PUT", f"/booking/{booking_id}", json=booking, headers=self._auth(token))

    def patch(self, booking_id: int, fields: dict, token: str | None = None) -> requests.Response:
        return self._send("PATCH", f"/booking/{booking_id}", json=fields, headers=self._auth(token))

    def delete(self, booking_id: int, token: str | None = None) -> requests.Response:
        return self._send("DELETE", f"/booking/{booking_id}", headers=self._auth(token))

    def _send(self, method: str, path: str, **kwargs) -> requests.Response:
        with allure.step(f"{method} {path}"):
            response = self.session.request(method, self.base_url + path, timeout=30, **kwargs)
            if "json" in kwargs:
                allure.attach(json.dumps(kwargs["json"], indent=2), "request body", allure.attachment_type.JSON)
            allure.attach(
                f"{response.status_code}\n\n{response.text[:5000]}", "response", allure.attachment_type.TEXT
            )
            return response

    @staticmethod
    def _auth(token: str | None) -> dict:
        return {"Cookie": f"token={token}"} if token else {}
