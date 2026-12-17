"""Modular AI layer supporting Amazon Bedrock with deterministic local NLP fallback."""

import json
import logging
import re
from typing import Any, Dict, List, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from models.constants import PHOTOGRAPHY_CATEGORIES, PHOTOGRAPHY_STYLES

logger = logging.getLogger(__name__)

POSITIVE_WORDS = {
    "amazing",
    "awesome",
    "beautiful",
    "best",
    "breathtaking",
    "brilliant",
    "candid",
    "creative",
    "excellent",
    "fantastic",
    "friendly",
    "gorgeous",
    "great",
    "helpful",
    "incredible",
    "love",
    "loved",
    "memorable",
    "outstanding",
    "patient",
    "perfect",
    "professional",
    "punctual",
    "responsive",
    "stunning",
    "superb",
    "talented",
    "timely",
    "wonderful",
}

NEGATIVE_WORDS = {
    "awful",
    "bad",
    "boring",
    "cancelled",
    "delayed",
    "disappointed",
    "expensive",
    "late",
    "mediocre",
    "missed",
    "poor",
    "rude",
    "slow",
    "terrible",
    "unprofessional",
    "unresponsive",
    "worst",
}

KNOWN_CITIES = [
    "Bengaluru",
    "Bangalore",
    "Mumbai",
    "Delhi",
    "New Delhi",
    "Hyderabad",
    "Chennai",
    "Pune",
    "Kolkata",
    "Jaipur",
    "Goa",
    "Udaipur",
    "Kochi",
    "Ahmedabad",
    "Chandigarh",
]


class AIService:
    """Modular AI service using Amazon Bedrock when configured, with local deterministic intelligence."""

    def __init__(
        self,
        provider: str = "local",
        model_id: str = "anthropic.claude-3-haiku-20240307-v1:0",
        aws_region: str = "us-east-1",
    ):
        self.provider = provider
        self.model_id = model_id
        self.aws_region = aws_region
        self._bedrock = None
        if self.provider == "bedrock":
            try:
                self._bedrock = boto3.client(
                    "bedrock-runtime", region_name=self.aws_region
                )
            except Exception as exc:
                logger.warning("Bedrock client initialization failed: %s", exc)

    def health_check(self) -> Dict[str, Any]:
        return {
            "provider": self.provider,
            "status": "ok" if (self.provider != "bedrock" or self._bedrock is not None) else "error",
            "region": self.aws_region if self.provider == "bedrock" else "local",
            "model_id": self.model_id if self.provider == "bedrock" else "deterministic-weighted-v1",
        }

    def _invoke_bedrock(self, prompt: str, max_tokens: int = 240) -> Optional[str]:
        """Call Amazon Bedrock Converse API; returns None if unavailable so callers fall back cleanly."""
        if self.provider != "bedrock" or not self._bedrock:
            return None
        try:
            resp = self._bedrock.converse(
                modelId=self.model_id,
                messages=[{"role": "user", "content": [{"text": prompt}]}],
                inferenceConfig={"maxTokens": max_tokens, "temperature": 0.4},
            )
            content = resp.get("output", {}).get("message", {}).get("content", [])
            if content and "text" in content[0]:
                return content[0]["text"].strip()
        except (BotoCoreError, ClientError, KeyError, IndexError) as exc:
            logger.warning("Bedrock call failed, using deterministic fallback: %s", exc)
        return None

    # ------------------------------------------------------------------
    # 1. Smart Natural-Language Search Query Parser
    # ------------------------------------------------------------------
    def parse_smart_search(self, query: str) -> Dict[str, Any]:
        """Extract structured search filters from a natural language photography query."""
        text = (query or "").strip()
        lower = text.lower()
        parsed: Dict[str, Any] = {
            "raw_query": text,
            "category": None,
            "city": None,
            "max_budget": None,
            "min_experience": None,
            "style": None,
            "indoor_outdoor": None,
            "keywords": [],
            "engine": "local-nlp",
        }

        if not text:
            return parsed

        # Category extraction (longest match first so "Pre-Wedding" beats "Wedding")
        for cat in sorted(PHOTOGRAPHY_CATEGORIES, key=len, reverse=True):
            cat_l = cat.lower()
            if cat_l in lower or cat_l.replace(" photography", "") in lower:
                parsed["category"] = cat
                break

        # City extraction
        for city in KNOWN_CITIES:
            if re.search(rf"\b{re.escape(city.lower())}\b", lower):
                parsed["city"] = "Bengaluru" if city.lower() == "bangalore" else city
                break

        # Budget extraction: "under 35000", "below 50k", "max 25,000"
        budget_match = re.search(
            r"(?:under|below|max|budget|within|upto|up to|less than)\s*[₹rs.]*\s*([\d,]+)\s*(k)?",
            lower,
        )
        if not budget_match:
            budget_match = re.search(r"[₹]\s*([\d,]+)\s*(k)?", lower)
        if budget_match:
            raw_num = int(budget_match.group(1).replace(",", ""))
            if budget_match.group(2) == "k":
                raw_num *= 1000
            parsed["max_budget"] = raw_num
        elif "budget" in lower or "affordable" in lower or "cheap" in lower:
            parsed["max_budget"] = 25000

        # Experience extraction: "5+ years", "experienced"
        exp_match = re.search(r"(\d+)\s*\+?\s*(?:yrs|years)", lower)
        if exp_match:
            parsed["min_experience"] = int(exp_match.group(1))
        elif "senior" in lower or "veteran" in lower or "experienced" in lower:
            parsed["min_experience"] = 5

        # Style extraction
        for style in PHOTOGRAPHY_STYLES:
            if style.lower() in lower:
                parsed["style"] = style
                break

        # Indoor/Outdoor extraction
        if "outdoor" in lower or "beach" in lower or "destination" in lower or "garden" in lower:
            parsed["indoor_outdoor"] = "Outdoor"
        elif "indoor" in lower or "studio" in lower:
            parsed["indoor_outdoor"] = "Indoor"

        stop_words = {
            "i", "need", "a", "an", "the", "for", "in", "on", "at", "with", "under",
            "below", "photographer", "photography", "shoot", "looking", "find", "me",
            "best", "good", "near", "my", "to", "of", "and",
        }
        tokens = [w for w in re.findall(r"[a-zA-Z]+", lower) if w not in stop_words and len(w) > 2]
        parsed["keywords"] = tokens[:8]
        return parsed

    # ------------------------------------------------------------------
    # 2. Personalized Recommendation Explanation
    # ------------------------------------------------------------------
    def generate_recommendation_explanation(
        self,
        criteria: Dict[str, Any],
        photographer: Dict[str, Any],
        breakdown: Dict[str, float],
        availability_info: Dict[str, Any],
    ) -> str:
        """Generate a human-friendly reason why this photographer matches the user's brief."""
        bedrock_text = None
        if self.provider == "bedrock" and self._bedrock:
            prompt = (
                "Write a concise 2-sentence explanation (max 45 words) explaining why this "
                "photographer is recommended for the customer's shoot. Only state verified facts.\n"
                f"Customer request: {json.dumps(criteria, default=str)}\n"
                f"Photographer: {photographer.get('full_name')} in {photographer.get('city')}, "
                f"{photographer.get('experience_years')} yrs exp, categories {photographer.get('categories')}, "
                f"styles {photographer.get('styles')}, starting price ₹{photographer.get('starting_price')}, "
                f"rating {photographer.get('rating')}/5 ({photographer.get('review_count')} reviews).\n"
                f"Availability: {availability_info.get('label')}."
            )
            bedrock_text = self._invoke_bedrock(prompt, max_tokens=120)

        if bedrock_text:
            return bedrock_text

        reasons: List[str] = []
        req_cat = criteria.get("category")
        if req_cat and req_cat in photographer.get("categories", []):
            reasons.append(f"specializes in {req_cat}")
        if criteria.get("city") and criteria["city"].lower() in photographer.get("city", "").lower():
            reasons.append(f"based locally in {photographer.get('city')}")
        budget = criteria.get("budget")
        starting = float(photographer.get("starting_price", 0) or 0)
        if budget and starting <= float(budget):
            reasons.append(f"fits comfortably within your ₹{int(float(budget)):,} budget")
        if availability_info.get("is_available") is True and criteria.get("event_date"):
            reasons.append(f"confirmed available on {criteria['event_date']}")
        rating = float(photographer.get("rating", 0) or 0)
        if rating >= 4.5:
            reasons.append(f"top-rated ({rating:.1f}★ across {photographer.get('review_count', 0)} reviews)")
        style = criteria.get("style")
        if style and style.lower() in [s.lower() for s in photographer.get("styles", [])]:
            reasons.append(f"known for {style.lower()} storytelling")
        if not reasons:
            reasons.append(
                f"brings {photographer.get('experience_years', 0)}+ years of versatile experience"
            )

        lead = f"{photographer.get('full_name')} " + ", ".join(reasons[:3]) + "."
        if len(reasons) > 3:
            lead += f" Also {reasons[3]}."
        return lead

    # ------------------------------------------------------------------
    # 3. AI Photographer Bio Generator
    # ------------------------------------------------------------------
    def generate_photographer_bio(
        self,
        full_name: str,
        city: str,
        categories: List[str],
        experience_years: int,
        styles: List[str],
    ) -> str:
        """Draft a polished studio description for a photographer profile."""
        if self.provider == "bedrock" and self._bedrock:
            prompt = (
                f"Write a warm, professional 3-sentence photographer bio for {full_name} "
                f"based in {city} with {experience_years} years of experience specializing in "
                f"{', '.join(categories)} with {', '.join(styles)} aesthetics."
            )
            generated = self._invoke_bedrock(prompt, max_tokens=160)
            if generated:
                return generated

        cats_str = ", ".join(categories[:3]) if categories else "bespoke photography"
        styles_str = " and ".join(styles[:2]) if styles else "candid and editorial"
        return (
            f"{full_name} is a {city or 'destination'}-based visual storyteller with "
            f"{experience_years} years of professional experience capturing timeless moments. "
            f"Specializing in {cats_str}, their signature approach blends {styles_str.lower()} "
            f"framing with natural light and thoughtful direction. Every session is tailored to "
            f"preserve authentic emotion with gallery-grade finishing."
        )

    # ------------------------------------------------------------------
    # 4. AI Review Sentiment Analysis
    # ------------------------------------------------------------------
    def analyze_review_sentiment(self, comment: str, rating: int) -> Dict[str, Any]:
        """Classify review sentiment and extract key highlight themes."""
        text = (comment or "").lower()
        words = set(re.findall(r"[a-z]+", text))
        pos_hits = sorted(words & POSITIVE_WORDS)
        neg_hits = sorted(words & NEGATIVE_WORDS)

        score = (int(rating) - 3) * 0.25 + (len(pos_hits) * 0.15) - (len(neg_hits) * 0.25)
        score = max(-1.0, min(1.0, round(score, 2)))

        if rating >= 4 and score >= 0:
            sentiment = "Positive"
        elif rating <= 2 or score < -0.15:
            sentiment = "Needs Attention"
        else:
            sentiment = "Neutral"

        themes = []
        if words & {"punctual", "timely", "early", "schedule", "fast"}:
            themes.append("Punctuality & Delivery")
        if words & {"candid", "creative", "stunning", "beautiful", "gorgeous", "framing"}:
            themes.append("Creative Quality")
        if words & {"friendly", "patient", "comfortable", "helpful", "professional"}:
            themes.append("Client Experience")
        if words & {"budget", "value", "worth", "price", "affordable"}:
            themes.append("Value for Money")
        if not themes:
            themes.append("Overall Satisfaction" if rating >= 4 else "Service Feedback")

        return {
            "sentiment": sentiment,
            "score": score,
            "themes": themes,
        }

    # ------------------------------------------------------------------
    # 5. Image Upload Policy Check
    # ------------------------------------------------------------------
    def moderate_image_metadata(
        self, filename: str, size_bytes: int, content_type: str
    ) -> Dict[str, Any]:
        """Basic automated moderation hook for uploaded portfolio media."""
        blocked_terms = {"nsfw", "spam", "malware", "script"}
        lower_name = (filename or "").lower()
        flagged = any(term in lower_name for term in blocked_terms)
        return {
            "approved": not flagged and size_bytes > 0,
            "reason": "Blocked filename term detected" if flagged else "Passed automated check",
            "content_type": content_type,
        }
