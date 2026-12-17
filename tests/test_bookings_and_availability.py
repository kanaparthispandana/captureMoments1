"""Tests for availability calendar, booking creation, double-booking prevention, and status transitions."""

from tests.conftest import future_date, login_token


def test_booking_lifecycle_and_double_booking_prevention(client):
    cust_token = login_token(client, "ananya@demo.capturemoments.ai", "Customer@123")
    ph_token = login_token(client, "aarav@studio.capturemoments.ai", "Photo@123")
    cust_h = {"Authorization": f"Bearer {cust_token}"}
    ph_h = {"Authorization": f"Bearer {ph_token}"}

    target_date = future_date(14)  # Seeded open date

    # 1. Availability check returns available
    chk = client.get(f"/api/availability/ph_aarav_mehta/check?date={target_date}&time=10:00")
    assert chk.status_code == 200
    assert chk.get_json()["available"] is True

    # 2. Blocked date cannot be booked
    blocked_date = future_date(4)
    blocked_res = client.post(
        "/api/bookings",
        headers=cust_h,
        json={
            "photographer_id": "ph_aarav_mehta",
            "category": "Wedding",
            "event_date": blocked_date,
            "event_time": "10:00",
            "location": "Bengaluru Palace",
        },
    )
    assert blocked_res.status_code == 409

    # 3. Create valid booking
    create_res = client.post(
        "/api/bookings",
        headers=cust_h,
        json={
            "photographer_id": "ph_aarav_mehta",
            "category": "Pre-Wedding",
            "service_id": "srv_ph_aarav_mehta_2",
            "event_date": target_date,
            "event_time": "10:00",
            "location": "Cubbon Park, Bengaluru",
            "requirements": "Morning editorial couple shoot",
        },
    )
    assert create_res.status_code == 201
    booking_id = create_res.get_json()["booking"]["booking_id"]
    assert create_res.get_json()["booking"]["status"] == "Pending"

    # 4. Double booking at overlapping time MUST fail with 409
    overlap_res = client.post(
        "/api/bookings",
        headers=cust_h,
        json={
            "photographer_id": "ph_aarav_mehta",
            "category": "Wedding",
            "event_date": target_date,
            "event_time": "12:00",
            "location": "Indiranagar, Bengaluru",
        },
    )
    assert overlap_res.status_code == 409

    # 5. Photographer accepts -> Customer confirms -> Photographer completes
    assert (
        client.patch(
            f"/api/bookings/{booking_id}/status",
            headers=ph_h,
            json={"status": "Accepted"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/bookings/{booking_id}/status",
            headers=cust_h,
            json={"status": "Confirmed"},
        ).status_code
        == 200
    )
    comp = client.patch(
        f"/api/bookings/{booking_id}/status",
        headers=ph_h,
        json={"status": "Completed"},
    )
    assert comp.status_code == 200
    assert comp.get_json()["booking"]["status"] == "Completed"

    # 6. Verify notifications were dispatched to customer
    notifs = client.get("/api/notifications", headers=cust_h)
    assert notifs.status_code == 200
    assert any(n.get("booking_id") == booking_id for n in notifs.get_json()["notifications"])
