"""Tests for registration, login, password hashing, and RBAC authentication."""

from tests.conftest import login_token


def test_customer_registration_and_duplicate_email(client):
    payload = {
        "full_name": "Kiran Rao",
        "email": "kiran@example.com",
        "mobile": "+91 98450 99887",
        "password": "Password123",
        "confirm_password": "Password123",
        "city": "Bengaluru",
        "preferred_category": "Wedding",
    }
    res = client.post("/api/auth/register/customer", json=payload)
    assert res.status_code == 201
    data = res.get_json()
    assert data["token"]
    assert data["user"]["email"] == "kiran@example.com"
    assert "password_hash" not in data["user"]

    # Duplicate email must fail with 409
    dup = client.post("/api/auth/register/customer", json=payload)
    assert dup.status_code == 409


def test_customer_registration_validation_errors(client):
    res = client.post(
        "/api/auth/register/customer",
        json={
            "full_name": "A",
            "email": "invalid-email",
            "mobile": "123",
            "password": "short",
            "confirm_password": "mismatch",
            "city": "",
        },
    )
    assert res.status_code == 400
    errors = res.get_json()["errors"]
    assert "email" in errors
    assert "password" in errors
    assert "confirm_password" in errors


def test_photographer_registration_pending_verification(client):
    res = client.post(
        "/api/auth/register/photographer",
        json={
            "full_name": "Zoya Lens Studio",
            "email": "zoya@studio.test",
            "phone": "+91 99112 23344",
            "password": "StudioPass9",
            "confirm_password": "StudioPass9",
            "city": "Hyderabad",
            "experience_years": 6,
            "categories": ["Fashion", "Portrait"],
            "starting_price": 24000,
            "description": "High-fashion editorial and portrait photography studio in Hyderabad.",
        },
    )
    assert res.status_code == 201
    data = res.get_json()
    assert data["photographer"]["verification_status"] == "pending"
    assert data["user"]["role"] == "photographer"


def test_login_and_rbac_enforcement(client):
    # Unauthenticated request rejected
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/admin/dashboard").status_code == 401

    # Customer cannot access photographer or admin routes
    cust_token = login_token(client, "ananya@demo.capturemoments.ai", "Customer@123")
    headers = {"Authorization": f"Bearer {cust_token}"}
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.get("/api/photographers/me", headers=headers).status_code == 403
    assert client.get("/api/admin/dashboard", headers=headers).status_code == 403
