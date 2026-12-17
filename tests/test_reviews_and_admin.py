"""Tests for reviews, rating updates, and admin governance APIs."""

from tests.conftest import future_date, login_token


def test_review_rules_and_duplicate_prevention(client):
    cust_token = login_token(client, "ananya@demo.capturemoments.ai", "Customer@123")
    ph_token = login_token(client, "nisha@studio.capturemoments.ai", "Photo@123")
    cust_h = {"Authorization": f"Bearer {cust_token}"}
    ph_h = {"Authorization": f"Bearer {ph_token}"}

    # Confirmed booking bk_demo_1003 cannot be reviewed before Completed
    early = client.post(
        "/api/reviews",
        headers=cust_h,
        json={"booking_id": "bk_demo_1003", "rating": 5, "comment": "Too early review"},
    )
    assert early.status_code == 400

    # Complete bk_demo_1003 then submit review
    assert (
        client.patch(
            "/api/bookings/bk_demo_1003/status",
            headers=ph_h,
            json={"status": "Completed"},
        ).status_code
        == 200
    )
    ok = client.post(
        "/api/reviews",
        headers=cust_h,
        json={
            "booking_id": "bk_demo_1003",
            "rating": 5,
            "comment": "Wonderful birthday storytelling and super friendly with kids!",
        },
    )
    assert ok.status_code == 201

    # Duplicate review for same booking must be rejected with 409
    dup = client.post(
        "/api/reviews",
        headers=cust_h,
        json={
            "booking_id": "bk_demo_1003",
            "rating": 4,
            "comment": "Duplicate submission attempt",
        },
    )
    assert dup.status_code == 409


def test_admin_approvals_suspension_and_reports(client):
    admin_token = login_token(
        client, "admin@capturemoments.ai", "Admin@Capture2026!", admin=True
    )
    adm_h = {"Authorization": f"Bearer {admin_token}"}

    dash = client.get("/api/admin/dashboard", headers=adm_h)
    assert dash.status_code == 200
    assert dash.get_json()["kpis"]["pending_photographers"] == 1

    # Approve pending photographer ph_dev_kulkarni
    app_res = client.patch(
        "/api/admin/photographers/ph_dev_kulkarni/verify",
        headers=adm_h,
        json={"verification_status": "approved"},
    )
    assert app_res.status_code == 200
    assert app_res.get_json()["photographer"]["verification_status"] == "approved"

    # Now public list includes 7 approved photographers
    assert client.get("/api/photographers").get_json()["total"] == 7

    # Suspend customer and verify login blocked
    susp = client.patch(
        "/api/admin/users/usr_cust_meera/status",
        headers=adm_h,
        json={"status": "suspended"},
    )
    assert susp.status_code == 200
    blocked_login = client.post(
        "/api/auth/login",
        json={"email": "meera@demo.capturemoments.ai", "password": "Customer@123"},
    )
    assert blocked_login.status_code == 403

    # Reports endpoint
    rep = client.get("/api/admin/reports", headers=adm_h)
    assert rep.status_code == 200
    assert "revenue_by_category" in rep.get_json()
