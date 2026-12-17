"""Tests for photographer search, filtering, sorting, and AI recommendations."""

from tests.conftest import future_date


def test_photographer_search_filters_and_sorting(client):
    # All approved demo photographers (6 approved, 1 pending excluded)
    res = client.get("/api/photographers")
    assert res.status_code == 200
    data = res.get_json()
    assert data["total"] == 6
    assert all(p["verification_status"] == "approved" for p in data["photographers"])

    # Filter by category & city
    res_filtered = client.get("/api/photographers?category=Wedding&city=Bengaluru")
    assert res_filtered.status_code == 200
    names = [p["full_name"] for p in res_filtered.get_json()["photographers"]]
    assert "Aarav Mehta" in names

    # Sort by lowest_price
    res_sorted = client.get("/api/photographers?sort=lowest_price")
    prices = [p["starting_price"] for p in res_sorted.get_json()["photographers"]]
    assert prices == sorted(prices)


def test_ai_recommendation_engine_and_real_availability(client):
    open_day = future_date(5)
    blocked_day = future_date(4)  # Seeded blocked date

    res = client.post(
        "/api/ai/recommend",
        json={
            "category": "Wedding",
            "city": "Bengaluru",
            "event_date": open_day,
            "budget": 40000,
            "style": "Candid",
            "indoor_outdoor": "Both",
            "experience_preference": "Senior (7+ years)",
            "special_requirements": "Natural light golden hour storytelling",
        },
    )
    assert res.status_code == 200
    body = res.get_json()
    assert body["heading"] == "Best Matches For You"
    recs = body["recommendations"]
    assert len(recs) > 0
    top = recs[0]
    assert top["photographer"]["full_name"] == "Aarav Mehta"
    assert top["match_percentage"] >= 75
    assert top["availability"]["is_available"] is True
    assert top["why_recommended"]

    # On blocked date, availability must accurately report unavailable (never invented)
    res_blocked = client.post(
        "/api/ai/recommend",
        json={"category": "Wedding", "city": "Bengaluru", "event_date": blocked_day},
    )
    assert res_blocked.status_code == 200
    aarav_match = next(
        r for r in res_blocked.get_json()["recommendations"]
        if r["photographer"]["photographer_id"] == "ph_aarav_mehta"
    )
    assert aarav_match["availability"]["is_available"] is False


def test_ai_smart_search_and_sentiment(client):
    res = client.get("/api/ai/smart-search?q=candid%20wedding%20in%20Bengaluru%20under%2040000")
    assert res.status_code == 200
    data = res.get_json()
    assert data["parsed_intent"]["category"] == "Wedding"
    assert data["parsed_intent"]["city"] == "Bengaluru"
    assert data["parsed_intent"]["max_budget"] == 40000
    assert any(p["full_name"] == "Aarav Mehta" for p in data["photographers"])

    sent = client.post(
        "/api/ai/sentiment",
        json={"rating": 5, "comment": "Punctual, creative, and breathtaking candid photos!"},
    )
    assert sent.status_code == 200
    assert sent.get_json()["sentiment"] == "Positive"


def test_photographer_services_and_invalid_duration_guard(client):
    srv_res = client.get("/api/photographers/ph_aarav_mehta/services")
    assert srv_res.status_code == 200
    assert srv_res.get_json()["total"] >= 2

    bad_dur = client.get(
        f"/api/availability/ph_aarav_mehta/check?date={future_date(5)}&duration_hours=abc"
    )
    assert bad_dur.status_code == 400
