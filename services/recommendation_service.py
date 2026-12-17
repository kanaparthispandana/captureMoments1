"""AI Photographer Recommendation Engine combining weighted scoring and real availability."""

from typing import Any, Dict, List, Optional

from models.constants import ACTIVE_BOOKING_STATUSES
from models.schemas import sanitize_photographer, validate_date_str


class RecommendationService:
    """Computes personalized photographer recommendations without fabricating availability."""

    def __init__(self, db, ai_service):
        self.db = db
        self.ai_service = ai_service

    def check_real_availability(
        self, photographer_id: str, event_date: Optional[str]
    ) -> Dict[str, Any]:
        """Inspect real Availability calendar and Bookings records for a given date."""
        if not event_date:
            return {
                "checked": False,
                "is_available": None,
                "label": "Select date to verify",
                "reason": "No event date supplied",
            }
        ok, _ = validate_date_str(event_date)
        if not ok:
            return {
                "checked": False,
                "is_available": None,
                "label": "Invalid date format",
                "reason": "Expected YYYY-MM-DD",
            }

        slot = self.db.get_availability(photographer_id, event_date)
        if slot and slot.get("status") == "blocked":
            return {
                "checked": True,
                "is_available": False,
                "label": f"Blocked on {event_date}",
                "reason": slot.get("note") or "Date marked unavailable by photographer",
            }

        bookings = self.db.list_bookings_by_photographer(photographer_id)
        conflicts = [
            b
            for b in bookings
            if b.get("event_date") == event_date
            and b.get("status") in ACTIVE_BOOKING_STATUSES
        ]
        if conflicts:
            return {
                "checked": True,
                "is_available": False,
                "label": f"Booked on {event_date}",
                "reason": f"Already has {len(conflicts)} active booking(s) on {event_date}",
            }

        if slot and slot.get("status") == "available":
            return {
                "checked": True,
                "is_available": True,
                "label": f"Available on {event_date}",
                "reason": "Confirmed open on photographer calendar",
            }

        # Check if photographer maintains explicit open dates
        all_slots = self.db.list_availability(photographer_id)
        if any(s.get("status") == "available" for s in all_slots):
            return {
                "checked": True,
                "is_available": False,
                "label": f"Not listed open on {event_date}",
                "reason": "Date is not currently marked available in photographer calendar",
            }

        return {
            "checked": True,
            "is_available": True,
            "label": f"Open for inquiry on {event_date}",
            "reason": "No conflicting bookings or blocked dates found",
        }

    def recommend(self, criteria: Dict[str, Any], limit: int = 8) -> List[Dict[str, Any]]:
        """Score and rank approved active photographers against all 8 customer inputs."""
        photographers = self.db.list_photographers(only_approved=True, only_active=True)

        req_category = (criteria.get("category") or "").strip()
        req_city = (criteria.get("city") or criteria.get("location") or "").strip().lower()
        req_date = (criteria.get("event_date") or "").strip()
        req_budget = criteria.get("budget")
        req_budget_val = float(req_budget) if req_budget not in (None, "", 0, "0") else None
        req_style = (criteria.get("style") or "").strip().lower()
        req_setting = (criteria.get("indoor_outdoor") or "").strip().lower()
        req_exp = (criteria.get("experience_preference") or "").strip().lower()
        req_notes = (criteria.get("special_requirements") or "").strip().lower()

        results: List[Dict[str, Any]] = []

        for ph in photographers:
            breakdown: Dict[str, float] = {}

            # 1. Category Match (25 pts)
            ph_cats = [c.lower() for c in ph.get("categories", [])]
            if not req_category:
                cat_score = 18.0
            elif req_category.lower() in ph_cats:
                cat_score = 25.0
            elif "other" in ph_cats:
                cat_score = 10.0
            else:
                cat_score = 3.0
            breakdown["category"] = cat_score

            # 2. Location Match (15 pts)
            ph_city = (ph.get("city") or "").lower()
            if not req_city:
                loc_score = 10.0
            elif req_city == ph_city or req_city in ph_city or ph_city in req_city:
                loc_score = 15.0
            elif "travel" in " ".join(ph_cats):
                loc_score = 9.0
            else:
                loc_score = 3.0
            breakdown["location"] = loc_score

            # 3. Budget Fit (20 pts)
            starting = float(ph.get("starting_price", 0) or 0)
            if not req_budget_val:
                budget_score = 14.0
            elif starting <= req_budget_val:
                ratio = starting / req_budget_val if req_budget_val else 1.0
                # Sweet spot is 50%-100% of budget
                budget_score = 20.0 if ratio >= 0.45 else 17.0
            elif starting <= req_budget_val * 1.2:
                budget_score = 11.0
            elif starting <= req_budget_val * 1.45:
                budget_score = 5.0
            else:
                budget_score = 1.0
            breakdown["budget"] = budget_score

            # 4. Real Availability Check (15 pts)
            avail = self.check_real_availability(ph["photographer_id"], req_date)
            if not avail["checked"]:
                avail_score = 10.0
            elif avail["is_available"]:
                avail_score = 15.0
            else:
                avail_score = 0.0
            breakdown["availability"] = avail_score

            # 5. Rating & Reviews (10 pts)
            rating = float(ph.get("rating", 0) or 0)
            reviews_cnt = int(ph.get("review_count", 0) or 0)
            rating_score = (rating / 5.0) * 8.0 + min(2.0, reviews_cnt * 0.25)
            breakdown["rating"] = round(rating_score, 2)

            # 6. Experience Preference (5 pts)
            exp_yrs = int(ph.get("experience_years", 0) or 0)
            if not req_exp or req_exp == "any":
                exp_score = min(5.0, 2.5 + exp_yrs * 0.3)
            elif "senior" in req_exp or "7+" in req_exp or "expert" in req_exp:
                exp_score = 5.0 if exp_yrs >= 7 else (3.0 if exp_yrs >= 4 else 1.0)
            elif "mid" in req_exp or "3+" in req_exp:
                exp_score = 5.0 if exp_yrs >= 3 else 2.5
            else:
                exp_score = 4.5
            breakdown["experience"] = round(exp_score, 2)

            # 7. Style, Indoor/Outdoor & Special Requirements (10 pts)
            style_score = 0.0
            ph_styles = [s.lower() for s in ph.get("styles", [])]
            if not req_style or req_style in ph_styles:
                style_score += 4.5
            else:
                style_score += 1.5

            ph_setting = (ph.get("indoor_outdoor") or "both").lower()
            if not req_setting or req_setting == "both" or ph_setting == "both" or req_setting == ph_setting:
                style_score += 2.5
            else:
                style_score += 0.5

            if req_notes:
                corpus = " ".join(
                    [
                        ph.get("description", ""),
                        " ".join(ph.get("categories", [])),
                        " ".join(ph.get("styles", [])),
                        ph.get("city", ""),
                    ]
                ).lower()
                tokens = [t for t in req_notes.split() if len(t) > 2]
                hits = sum(1 for t in tokens if t in corpus)
                style_score += min(3.0, (hits / max(1, len(tokens))) * 3.0)
            else:
                style_score += 2.5
            breakdown["style_and_fit"] = round(style_score, 2)

            total = round(sum(breakdown.values()), 1)
            # Penalize if unavailable on requested date so available matches rise above booked ones
            if avail.get("checked") and avail.get("is_available") is False:
                total = min(total, 62.0)

            match_pct = int(max(15, min(99, round(total))))
            explanation = self.ai_service.generate_recommendation_explanation(
                criteria, ph, breakdown, avail
            )

            results.append(
                {
                    "photographer": sanitize_photographer(ph),
                    "match_percentage": match_pct,
                    "why_recommended": explanation,
                    "availability": avail,
                    "score_breakdown": breakdown,
                    "starting_price": float(ph.get("starting_price", 0)),
                    "rating": float(ph.get("rating", 0)),
                    "experience_years": int(ph.get("experience_years", 0)),
                }
            )

        results.sort(
            key=lambda x: (
                x["availability"].get("is_available") is not False,
                x["match_percentage"],
                x["rating"],
            ),
            reverse=True,
        )
        return results[:limit]
