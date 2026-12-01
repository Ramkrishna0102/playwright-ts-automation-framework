"""Service clients: one class per API, built on BaseApiClient.

Tests talk in business terms (create_book, get_token) instead of URLs.
"""
from framework.api_client import ApiResponse, BaseApiClient


class AuthClient(BaseApiClient):
    def get_token(self, username: str, password: str) -> ApiResponse:
        return self.post("/api/auth/token", json={"username": username, "password": password})


class BooksClient(BaseApiClient):
    PATH = "/api/books"

    def list_books(self, **params) -> ApiResponse:
        return self.get(self.PATH, params=params)

    def get_book(self, book_id: int) -> ApiResponse:
        return self.get(f"{self.PATH}/{book_id}")

    def create_book(self, payload: dict) -> ApiResponse:
        return self.post(self.PATH, json=payload)

    def update_book(self, book_id: int, payload: dict) -> ApiResponse:
        return self.put(f"{self.PATH}/{book_id}", json=payload)

    def patch_book(self, book_id: int, payload: dict) -> ApiResponse:
        return self.patch(f"{self.PATH}/{book_id}", json=payload)

    def delete_book(self, book_id: int) -> ApiResponse:
        return self.delete(f"{self.PATH}/{book_id}")


class RestfulBookerClient(BaseApiClient):
    """Public demo API (https://restful-booker.herokuapp.com) - external target."""

    def auth(self, username="admin", password="password123") -> ApiResponse:
        return self.post("/auth", json={"username": username, "password": password})

    def create_booking(self, payload: dict) -> ApiResponse:
        return self.post("/booking", json=payload)

    def get_booking(self, booking_id: int) -> ApiResponse:
        return self.get(f"/booking/{booking_id}")

    def update_booking(self, booking_id: int, payload: dict, token: str) -> ApiResponse:
        return self.put(f"/booking/{booking_id}", json=payload, headers={"Cookie": f"token={token}"})

    def delete_booking(self, booking_id: int, token: str) -> ApiResponse:
        return self.delete(f"/booking/{booking_id}", headers={"Cookie": f"token={token}"})
