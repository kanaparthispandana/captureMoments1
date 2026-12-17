"""Frontend page smoke tests verifying all 37 CaptureMoments application routes."""

import pytest


PUBLIC_AND_PORTAL_PATHS = [
    "/",
    "/about",
    "/photographers",
    "/photographers/ph_aarav_mehta",
    "/services",
    "/ai-finder",
    "/contact",
    "/login",
    "/register",
    "/customer/dashboard",
    "/customer/profile",
    "/customer/search",
    "/customer/ai-recommendations",
    "/customer/photographers/ph_aarav_mehta",
    "/customer/book",
    "/customer/bookings",
    "/customer/bookings/bk_demo_1001",
    "/customer/notifications",
    "/customer/reviews",
    "/photographer/dashboard",
    "/photographer/profile",
    "/photographer/portfolio",
    "/photographer/services",
    "/photographer/availability",
    "/photographer/requests",
    "/photographer/bookings/bk_demo_1001",
    "/photographer/earnings",
    "/photographer/notifications",
    "/admin/login",
    "/admin/dashboard",
    "/admin/customers",
    "/admin/photographers",
    "/admin/bookings",
    "/admin/reviews",
    "/admin/services",
    "/admin/reports",
    "/admin/settings",
]


@pytest.mark.parametrize("path", PUBLIC_AND_PORTAL_PATHS)
def test_all_pages_render_200(client, path):
    res = client.get(path)
    assert res.status_code == 200
    assert b"CaptureMoments" in res.data
