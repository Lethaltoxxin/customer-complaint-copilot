"""The only file in the app that talks to the API. The app never opens MySQL."""
import os
from pathlib import Path

import httpx
import streamlit as st
from dotenv import dotenv_values

# Only this one line is taken from .env: the app has no need for the database password.
API_URL = (os.getenv("API_URL") or dotenv_values(Path(__file__).parent.parent / ".env").get("API_URL")
           or "http://127.0.0.1:8000")
http = httpx.Client(base_url=API_URL, timeout=30)


class ApiError(Exception):
    """A message that is safe to show, plus any warnings that came with it."""

    def __init__(self, status: int, message: str, warnings=()):
        super().__init__(message)
        self.status, self.warnings = status, list(warnings)


def call(method: str, path: str, **options):
    token = st.session_state.get("token")
    if token:
        options["headers"] = {"Authorization": f"Bearer {token}"}
    try:
        response = http.request(method, path, **options)
    except httpx.TimeoutException:
        raise ApiError(0, "This is taking too long. Please try again.") from None
    except httpx.TransportError:
        raise ApiError(0, "The app cannot reach its API. Is the API running?") from None

    if response.status_code == 401 and token:  # the login ran out: forget it and show the login page
        log_out()
        st.session_state["notice"] = "Your login ran out. Please log in again."
        st.rerun()
    try:
        answer = response.json()
    except ValueError:
        raise ApiError(response.status_code, "The API gave an answer that the app cannot read.") from None
    if response.is_success:
        return answer
    detail = answer.get("detail", "Something went wrong.")
    if isinstance(detail, dict):
        raise ApiError(response.status_code, detail["message"], detail["warnings"])
    raise ApiError(response.status_code, str(detail))


def log_in(username: str, password: str) -> None:
    answer = call("POST", "/login", json={"username": username, "password": password})
    for key in ("token", "username", "role"):
        st.session_state[key] = answer[key]


def log_out() -> None:
    st.session_state.clear()


def choices() -> dict:
    """The words for the drop-down lists. Asked once per login."""
    if "choices" not in st.session_state:
        st.session_state["choices"] = call("GET", "/choices")
    return st.session_state["choices"]
