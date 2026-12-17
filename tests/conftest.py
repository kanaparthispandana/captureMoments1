"""Pytest fixtures for CaptureMoments."""

from datetime import datetime, timedelta, timezone
import pytest

from app import create_app
from config import TestingConfig
from seed import seed_demo_data


@pytest.fixture
def app():
    application = create_app(TestingConfig)
    seed_demo_data(application, force=True)
    return application


@pytest.fixture
def client(app):
    return app.test_client()


def future_date(days: int = 15) -> str:
    return (datetime.now(timezone.utc).date() + timedelta(days=days)).isoformat()


def login_token(client, email: str, password: str, admin: bool = False) -> str:
    endpoint = "/api/auth/admin/login" if admin else "/api/auth/login"
    resp = client.post(endpoint, json={"email": email, "password": password})
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["token"]
