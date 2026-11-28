import requests

from config import API_BASE_URL as BASE_URL


class BookerClient:
    """Thin wrapper over the restful-booker API."""

    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json", "Accept": "application/json"})

    def auth(self, username: str, password: str) -> requests.Response:
        return self.session.post(f"{self.base_url}/auth", json={"username": username, "password": password})

    def get_token(self, username: str, password: str) -> str:
        return self.auth(username, password).json()["token"]

    def create(self, booking: dict) -> requests.Response:
        return self.session.post(f"{self.base_url}/booking", json=booking)

    def get(self, booking_id: int) -> requests.Response:
        return self.session.get(f"{self.base_url}/booking/{booking_id}")

    def list_ids(self, **filters) -> requests.Response:
        return self.session.get(f"{self.base_url}/booking", params=filters)

    def update(self, booking_id: int, booking: dict, token: str | None = None) -> requests.Response:
        return self.session.put(f"{self.base_url}/booking/{booking_id}", json=booking, headers=self._auth(token))

    def patch(self, booking_id: int, fields: dict, token: str | None = None) -> requests.Response:
        return self.session.patch(f"{self.base_url}/booking/{booking_id}", json=fields, headers=self._auth(token))

    def delete(self, booking_id: int, token: str | None = None) -> requests.Response:
        return self.session.delete(f"{self.base_url}/booking/{booking_id}", headers=self._auth(token))

    @staticmethod
    def _auth(token: str | None) -> dict:
        return {"Cookie": f"token={token}"} if token else {}
