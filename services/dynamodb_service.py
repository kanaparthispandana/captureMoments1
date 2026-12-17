"""Database abstraction supporting Amazon DynamoDB, local JSON persistence, and in-memory store."""

from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import threading
from typing import Any, Dict, List, Optional
import uuid

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError

from models.constants import DEFAULT_SYSTEM_SETTINGS


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _to_dynamo(value: Any) -> Any:
    """Convert floats recursively into Decimal for DynamoDB compatibility."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamo(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_to_dynamo(v) for v in value]
    return value


def _from_dynamo(value: Any) -> Any:
    """Convert Decimal values recursively into int/float for JSON serialization."""
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    if isinstance(value, dict):
        return {k: _from_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamo(v) for v in value]
    return value


class DatabaseService:
    """Unified repository for Users, Photographers, Services, Availability, Bookings, Reviews, Notifications, and Settings."""

    def __init__(
        self,
        backend: str = "local",
        local_db_path: str = "data/local_db.json",
        aws_region: str = "ap-south-1",
        table_names: Optional[Dict[str, str]] = None,
        endpoint_url: Optional[str] = None,
    ):
        self.backend = backend
        self.local_db_path = Path(local_db_path)
        self.aws_region = aws_region
        self.table_names = table_names or {}
        self.endpoint_url = endpoint_url
        self._lock = threading.RLock()

        self._store: Dict[str, Dict[str, Any]] = {
            "users": {},
            "photographers": {},
            "services": {},
            "availability": {},
            "bookings": {},
            "reviews": {},
            "notifications": {},
            "settings": {},
            "contacts": {},
        }

        self._ddb = None
        if self.backend == "dynamodb":
            kwargs: Dict[str, Any] = {"region_name": self.aws_region}
            if self.endpoint_url:
                kwargs["endpoint_url"] = self.endpoint_url
            self._ddb = boto3.resource("dynamodb", **kwargs)
        elif self.backend == "local":
            self._load_local()

    # ------------------------------------------------------------------
    # Local JSON Persistence Helpers
    # ------------------------------------------------------------------
    def _load_local(self) -> None:
        with self._lock:
            if self.local_db_path.exists():
                try:
                    raw = json.loads(self.local_db_path.read_text(encoding="utf-8"))
                    for k in self._store:
                        if isinstance(raw.get(k), dict):
                            self._store[k] = raw[k]
                except (json.JSONDecodeError, OSError):
                    pass

    def _save_local(self) -> None:
        if self.backend != "local":
            return
        with self._lock:
            self.local_db_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self.local_db_path.with_suffix(".tmp")
            tmp_path.write_text(
                json.dumps(self._store, indent=2, default=str), encoding="utf-8"
            )
            tmp_path.replace(self.local_db_path)

    def _table(self, name: str):
        return self._ddb.Table(self.table_names[name])

    def health_check(self) -> Dict[str, Any]:
        if self.backend == "dynamodb":
            try:
                tbl = self._table("users")
                _ = tbl.table_status
                return {"backend": "dynamodb", "status": "ok"}
            except (BotoCoreError, ClientError, KeyError) as exc:
                return {"backend": "dynamodb", "status": "error", "detail": str(exc)}
        return {"backend": self.backend, "status": "ok"}

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------
    def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        now = utc_now_iso()
        user_id = user_data.get("user_id") or new_id("usr")
        record = {
            **user_data,
            "user_id": user_id,
            "PK": f"USER#{user_id}",
            "email": user_data["email"].strip().lower(),
            "status": user_data.get("status", "active"),
            "created_at": user_data.get("created_at", now),
            "updated_at": now,
        }
        if self.backend == "dynamodb":
            self._table("users").put_item(Item=_to_dynamo(record))
        else:
            with self._lock:
                self._store["users"][user_id] = record
                self._save_local()
        return _from_dynamo(record)

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        if not user_id:
            return None
        if self.backend == "dynamodb":
            res = self._table("users").get_item(Key={"PK": f"USER#{user_id}"})
            return _from_dynamo(res.get("Item"))
        with self._lock:
            item = self._store["users"].get(user_id)
            return dict(item) if item else None

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        if not email:
            return None
        normalized = email.strip().lower()
        if self.backend == "dynamodb":
            res = self._table("users").query(
                IndexName="EmailIndex",
                KeyConditionExpression=Key("email").eq(normalized),
                Limit=1,
            )
            items = res.get("Items", [])
            return _from_dynamo(items[0]) if items else None
        with self._lock:
            for u in self._store["users"].values():
                if u.get("email", "").lower() == normalized:
                    return dict(u)
            return None

    def update_user(self, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_user_by_id(user_id)
        if not existing:
            return None
        merged = {**existing, **updates, "updated_at": utc_now_iso()}
        if self.backend == "dynamodb":
            self._table("users").put_item(Item=_to_dynamo(merged))
        else:
            with self._lock:
                self._store["users"][user_id] = merged
                self._save_local()
        return _from_dynamo(merged)

    def list_users(self, role: Optional[str] = None) -> List[Dict[str, Any]]:
        if self.backend == "dynamodb":
            items = [_from_dynamo(i) for i in self._scan_all("users")]
        else:
            with self._lock:
                items = [dict(i) for i in self._store["users"].values()]
        if role:
            items = [u for u in items if u.get("role") == role]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items

    # ------------------------------------------------------------------
    # Photographers
    # ------------------------------------------------------------------
    def create_photographer(self, data: Dict[str, Any]) -> Dict[str, Any]:
        now = utc_now_iso()
        photographer_id = data.get("photographer_id") or new_id("ph")
        record = {
            **data,
            "photographer_id": photographer_id,
            "PK": f"PHOTOGRAPHER#{photographer_id}",
            "verification_status": data.get("verification_status", "pending"),
            "account_status": data.get("account_status", "active"),
            "rating": float(data.get("rating", 0.0)),
            "review_count": int(data.get("review_count", 0)),
            "portfolio": data.get("portfolio", []),
            "categories": data.get("categories", []),
            "styles": data.get("styles", ["Candid"]),
            "featured": bool(data.get("featured", False)),
            "created_at": data.get("created_at", now),
            "updated_at": now,
        }
        if self.backend == "dynamodb":
            self._table("photographers").put_item(Item=_to_dynamo(record))
        else:
            with self._lock:
                self._store["photographers"][photographer_id] = record
                self._save_local()
        return _from_dynamo(record)

    def get_photographer_by_id(self, photographer_id: str) -> Optional[Dict[str, Any]]:
        if not photographer_id:
            return None
        if self.backend == "dynamodb":
            res = self._table("photographers").get_item(
                Key={"PK": f"PHOTOGRAPHER#{photographer_id}"}
            )
            return _from_dynamo(res.get("Item"))
        with self._lock:
            item = self._store["photographers"].get(photographer_id)
            return dict(item) if item else None

    def get_photographer_by_user_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        if not user_id:
            return None
        if self.backend == "dynamodb":
            res = self._table("photographers").query(
                IndexName="UserIndex",
                KeyConditionExpression=Key("user_id").eq(user_id),
                Limit=1,
            )
            items = res.get("Items", [])
            return _from_dynamo(items[0]) if items else None
        with self._lock:
            for p in self._store["photographers"].values():
                if p.get("user_id") == user_id:
                    return dict(p)
            return None

    def update_photographer(
        self, photographer_id: str, updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        existing = self.get_photographer_by_id(photographer_id)
        if not existing:
            return None
        merged = {**existing, **updates, "updated_at": utc_now_iso()}
        if self.backend == "dynamodb":
            self._table("photographers").put_item(Item=_to_dynamo(merged))
        else:
            with self._lock:
                self._store["photographers"][photographer_id] = merged
                self._save_local()
        return _from_dynamo(merged)

    def list_photographers(
        self,
        only_approved: bool = False,
        only_active: bool = False,
    ) -> List[Dict[str, Any]]:
        if self.backend == "dynamodb":
            items = [_from_dynamo(i) for i in self._scan_all("photographers")]
        else:
            with self._lock:
                items = [dict(i) for i in self._store["photographers"].values()]
        if only_approved:
            items = [p for p in items if p.get("verification_status") == "approved"]
        if only_active:
            items = [p for p in items if p.get("account_status", "active") == "active"]
        return items

    # ------------------------------------------------------------------
    # Services
    # ------------------------------------------------------------------
    def create_service(self, data: Dict[str, Any]) -> Dict[str, Any]:
        now = utc_now_iso()
        service_id = data.get("service_id") or new_id("srv")
        photographer_id = data["photographer_id"]
        record = {
            **data,
            "service_id": service_id,
            "PK": f"PHOTOGRAPHER#{photographer_id}",
            "SK": f"SERVICE#{service_id}",
            "price": float(data.get("price", 0)),
            "duration_hours": int(data.get("duration_hours", 4)),
            "active": bool(data.get("active", True)),
            "created_at": data.get("created_at", now),
            "updated_at": now,
        }
        if self.backend == "dynamodb":
            self._table("services").put_item(Item=_to_dynamo(record))
        else:
            with self._lock:
                self._store["services"][f"{photographer_id}#{service_id}"] = record
                self._save_local()
        return _from_dynamo(record)

    def list_services_by_photographer(self, photographer_id: str) -> List[Dict[str, Any]]:
        if self.backend == "dynamodb":
            items = [
                _from_dynamo(i)
                for i in self._query_all(
                    "services",
                    KeyConditionExpression=Key("PK").eq(f"PHOTOGRAPHER#{photographer_id}")
                    & Key("SK").begins_with("SERVICE#"),
                )
            ]
        else:
            with self._lock:
                items = [
                    dict(s)
                    for s in self._store["services"].values()
                    if s.get("photographer_id") == photographer_id
                ]
        items.sort(key=lambda x: float(x.get("price", 0)))
        return items

    def get_service(self, photographer_id: str, service_id: str) -> Optional[Dict[str, Any]]:
        if self.backend == "dynamodb":
            res = self._table("services").get_item(
                Key={"PK": f"PHOTOGRAPHER#{photographer_id}", "SK": f"SERVICE#{service_id}"}
            )
            return _from_dynamo(res.get("Item"))
        with self._lock:
            item = self._store["services"].get(f"{photographer_id}#{service_id}")
            return dict(item) if item else None

    def update_service(
        self, photographer_id: str, service_id: str, updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        existing = self.get_service(photographer_id, service_id)
        if not existing:
            return None
        merged = {**existing, **updates, "updated_at": utc_now_iso()}
        if self.backend == "dynamodb":
            self._table("services").put_item(Item=_to_dynamo(merged))
        else:
            with self._lock:
                self._store["services"][f"{photographer_id}#{service_id}"] = merged
                self._save_local()
        return _from_dynamo(merged)

    def delete_service(self, photographer_id: str, service_id: str) -> bool:
        if self.backend == "dynamodb":
            res = self._table("services").delete_item(
                Key={"PK": f"PHOTOGRAPHER#{photographer_id}", "SK": f"SERVICE#{service_id}"},
                ReturnValues="ALL_OLD",
            )
            return bool(res.get("Attributes"))
        with self._lock:
            removed = self._store["services"].pop(f"{photographer_id}#{service_id}", None)
            if removed is not None:
                self._save_local()
                return True
            return False

    def list_all_services(self) -> List[Dict[str, Any]]:
        if self.backend == "dynamodb":
            return [_from_dynamo(i) for i in self._scan_all("services")]
        with self._lock:
            return [dict(s) for s in self._store["services"].values()]

    # ------------------------------------------------------------------
    # Availability
    # ------------------------------------------------------------------
    def set_availability(
        self, photographer_id: str, date_str: str, status: str, note: str = ""
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        record = {
            "PK": f"PHOTOGRAPHER#{photographer_id}",
            "SK": f"DATE#{date_str}",
            "photographer_id": photographer_id,
            "date": date_str,
            "status": status,  # "available" | "blocked"
            "note": note,
            "updated_at": now,
        }
        if self.backend == "dynamodb":
            self._table("availability").put_item(Item=_to_dynamo(record))
        else:
            with self._lock:
                self._store["availability"][f"{photographer_id}#{date_str}"] = record
                self._save_local()
        return _from_dynamo(record)

    def get_availability(self, photographer_id: str, date_str: str) -> Optional[Dict[str, Any]]:
        if self.backend == "dynamodb":
            res = self._table("availability").get_item(
                Key={"PK": f"PHOTOGRAPHER#{photographer_id}", "SK": f"DATE#{date_str}"}
            )
            return _from_dynamo(res.get("Item"))
        with self._lock:
            item = self._store["availability"].get(f"{photographer_id}#{date_str}")
            return dict(item) if item else None

    def list_availability(self, photographer_id: str) -> List[Dict[str, Any]]:
        if self.backend == "dynamodb":
            items = [
                _from_dynamo(i)
                for i in self._query_all(
                    "availability",
                    KeyConditionExpression=Key("PK").eq(f"PHOTOGRAPHER#{photographer_id}")
                    & Key("SK").begins_with("DATE#"),
                )
            ]
        else:
            with self._lock:
                items = [
                    dict(a)
                    for a in self._store["availability"].values()
                    if a.get("photographer_id") == photographer_id
                ]
        items.sort(key=lambda x: x.get("date", ""))
        return items

    def delete_availability(self, photographer_id: str, date_str: str) -> bool:
        if self.backend == "dynamodb":
            res = self._table("availability").delete_item(
                Key={"PK": f"PHOTOGRAPHER#{photographer_id}", "SK": f"DATE#{date_str}"},
                ReturnValues="ALL_OLD",
            )
            return bool(res.get("Attributes"))
        with self._lock:
            removed = self._store["availability"].pop(f"{photographer_id}#{date_str}", None)
            if removed is not None:
                self._save_local()
                return True
            return False

    # ------------------------------------------------------------------
    # Bookings
    # ------------------------------------------------------------------
    def create_booking(self, data: Dict[str, Any]) -> Dict[str, Any]:
        now = utc_now_iso()
        booking_id = data.get("booking_id") or new_id("bk")
        record = {
            **data,
            "booking_id": booking_id,
            "PK": f"BOOKING#{booking_id}",
            "status": data.get("status", "Pending"),
            "price": float(data.get("price", 0)),
            "duration_hours": int(data.get("duration_hours", 4)),
            "created_at": data.get("created_at", now),
            "updated_at": now,
        }
        if self.backend == "dynamodb":
            self._table("bookings").put_item(Item=_to_dynamo(record))
        else:
            with self._lock:
                self._store["bookings"][booking_id] = record
                self._save_local()
        return _from_dynamo(record)

    def get_booking(self, booking_id: str) -> Optional[Dict[str, Any]]:
        if not booking_id:
            return None
        if self.backend == "dynamodb":
            res = self._table("bookings").get_item(Key={"PK": f"BOOKING#{booking_id}"})
            return _from_dynamo(res.get("Item"))
        with self._lock:
            item = self._store["bookings"].get(booking_id)
            return dict(item) if item else None

    def list_bookings_by_customer(self, customer_id: str) -> List[Dict[str, Any]]:
        if self.backend == "dynamodb":
            items = [
                _from_dynamo(i)
                for i in self._query_all(
                    "bookings",
                    IndexName="CustomerIndex",
                    KeyConditionExpression=Key("customer_id").eq(customer_id),
                )
            ]
        else:
            with self._lock:
                items = [
                    dict(b)
                    for b in self._store["bookings"].values()
                    if b.get("customer_id") == customer_id
                ]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items

    def list_bookings_by_photographer(self, photographer_id: str) -> List[Dict[str, Any]]:
        if self.backend == "dynamodb":
            items = [
                _from_dynamo(i)
                for i in self._query_all(
                    "bookings",
                    IndexName="PhotographerIndex",
                    KeyConditionExpression=Key("photographer_id").eq(photographer_id),
                )
            ]
        else:
            with self._lock:
                items = [
                    dict(b)
                    for b in self._store["bookings"].values()
                    if b.get("photographer_id") == photographer_id
                ]
        items.sort(key=lambda x: (x.get("event_date", ""), x.get("event_time", "")), reverse=True)
        return items

    def list_all_bookings(self) -> List[Dict[str, Any]]:
        if self.backend == "dynamodb":
            items = [_from_dynamo(i) for i in self._scan_all("bookings")]
        else:
            with self._lock:
                items = [dict(b) for b in self._store["bookings"].values()]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items

    def update_booking(self, booking_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_booking(booking_id)
        if not existing:
            return None
        merged = {**existing, **updates, "updated_at": utc_now_iso()}
        if self.backend == "dynamodb":
            self._table("bookings").put_item(Item=_to_dynamo(merged))
        else:
            with self._lock:
                self._store["bookings"][booking_id] = merged
                self._save_local()
        return _from_dynamo(merged)

    # ------------------------------------------------------------------
    # Reviews
    # ------------------------------------------------------------------
    def create_review(self, data: Dict[str, Any]) -> Dict[str, Any]:
        now = utc_now_iso()
        review_id = data.get("review_id") or new_id("rev")
        photographer_id = data["photographer_id"]
        record = {
            **data,
            "review_id": review_id,
            "PK": f"PHOTOGRAPHER#{photographer_id}",
            "SK": f"REVIEW#{review_id}",
            "rating": int(data["rating"]),
            "created_at": data.get("created_at", now),
        }
        if self.backend == "dynamodb":
            self._table("reviews").put_item(Item=_to_dynamo(record))
        else:
            with self._lock:
                self._store["reviews"][f"{photographer_id}#{review_id}"] = record
                self._save_local()
        self.recalculate_photographer_rating(photographer_id)
        return _from_dynamo(record)

    def list_reviews_by_photographer(self, photographer_id: str) -> List[Dict[str, Any]]:
        if self.backend == "dynamodb":
            items = [
                _from_dynamo(i)
                for i in self._query_all(
                    "reviews",
                    KeyConditionExpression=Key("PK").eq(f"PHOTOGRAPHER#{photographer_id}")
                    & Key("SK").begins_with("REVIEW#"),
                )
            ]
        else:
            with self._lock:
                items = [
                    dict(r)
                    for r in self._store["reviews"].values()
                    if r.get("photographer_id") == photographer_id
                ]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items

    def get_review_by_booking(self, booking_id: str) -> Optional[Dict[str, Any]]:
        if self.backend == "dynamodb":
            res = self._table("reviews").query(
                IndexName="BookingReviewIndex",
                KeyConditionExpression=Key("booking_id").eq(booking_id),
                Limit=1,
            )
            items = res.get("Items", [])
            return _from_dynamo(items[0]) if items else None
        with self._lock:
            for r in self._store["reviews"].values():
                if r.get("booking_id") == booking_id:
                    return dict(r)
            return None

    def list_all_reviews(self) -> List[Dict[str, Any]]:
        if self.backend == "dynamodb":
            items = [_from_dynamo(i) for i in self._scan_all("reviews")]
        else:
            with self._lock:
                items = [dict(r) for r in self._store["reviews"].values()]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items

    def delete_review(self, photographer_id: str, review_id: str) -> bool:
        deleted = False
        if self.backend == "dynamodb":
            self._table("reviews").delete_item(
                Key={"PK": f"PHOTOGRAPHER#{photographer_id}", "SK": f"REVIEW#{review_id}"}
            )
            deleted = True
        else:
            with self._lock:
                removed = self._store["reviews"].pop(f"{photographer_id}#{review_id}", None)
                if removed is not None:
                    self._save_local()
                    deleted = True
        if deleted:
            self.recalculate_photographer_rating(photographer_id)
        return deleted

    def recalculate_photographer_rating(self, photographer_id: str) -> None:
        reviews = self.list_reviews_by_photographer(photographer_id)
        count = len(reviews)
        avg = round(sum(int(r.get("rating", 0)) for r in reviews) / count, 2) if count else 0.0
        self.update_photographer(
            photographer_id, {"rating": avg, "review_count": count}
        )

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------
    def create_notification(self, data: Dict[str, Any]) -> Dict[str, Any]:
        now = utc_now_iso()
        notif_id = data.get("notification_id") or new_id("ntf")
        user_id = data["user_id"]
        record = {
            **data,
            "notification_id": notif_id,
            "PK": f"USER#{user_id}",
            "SK": f"NOTIF#{now}#{notif_id}",
            "read": bool(data.get("read", False)),
            "created_at": data.get("created_at", now),
        }
        if self.backend == "dynamodb":
            self._table("notifications").put_item(Item=_to_dynamo(record))
        else:
            with self._lock:
                self._store["notifications"][f"{user_id}#{notif_id}"] = record
                self._save_local()
        return _from_dynamo(record)

    def list_notifications_by_user(self, user_id: str) -> List[Dict[str, Any]]:
        if self.backend == "dynamodb":
            return [
                _from_dynamo(i)
                for i in self._query_all(
                    "notifications",
                    KeyConditionExpression=Key("PK").eq(f"USER#{user_id}")
                    & Key("SK").begins_with("NOTIF#"),
                    ScanIndexForward=False,
                )
            ]
        with self._lock:
            items = [
                dict(n)
                for n in self._store["notifications"].values()
                if n.get("user_id") == user_id
            ]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items

    def mark_notification_read(self, user_id: str, notification_id: str) -> Optional[Dict[str, Any]]:
        notifications = self.list_notifications_by_user(user_id)
        target = next(
            (n for n in notifications if n.get("notification_id") == notification_id), None
        )
        if not target:
            return None
        target["read"] = True
        if self.backend == "dynamodb":
            self._table("notifications").put_item(Item=_to_dynamo(target))
        else:
            with self._lock:
                self._store["notifications"][f"{user_id}#{notification_id}"] = target
                self._save_local()
        return target

    def mark_all_notifications_read(self, user_id: str) -> int:
        notifications = self.list_notifications_by_user(user_id)
        count = 0
        for n in notifications:
            if not n.get("read"):
                self.mark_notification_read(user_id, n["notification_id"])
                count += 1
        return count

    # ------------------------------------------------------------------
    # Settings & Contact Messages
    # ------------------------------------------------------------------
    def get_system_settings(self) -> Dict[str, Any]:
        if self.backend == "dynamodb":
            res = self._table("settings").get_item(Key={"PK": "SETTING#SYSTEM"})
            item = _from_dynamo(res.get("Item"))
            if item:
                return {**DEFAULT_SYSTEM_SETTINGS, **item.get("value", {})}
            return dict(DEFAULT_SYSTEM_SETTINGS)
        with self._lock:
            stored = self._store["settings"].get("SYSTEM", {})
            return {**DEFAULT_SYSTEM_SETTINGS, **stored}

    def update_system_settings(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        current = self.get_system_settings()
        merged = {**current, **updates, "updated_at": utc_now_iso()}
        if self.backend == "dynamodb":
            self._table("settings").put_item(
                Item=_to_dynamo({"PK": "SETTING#SYSTEM", "value": merged})
            )
        else:
            with self._lock:
                self._store["settings"]["SYSTEM"] = merged
                self._save_local()
        return merged

    def create_contact_message(self, data: Dict[str, Any]) -> Dict[str, Any]:
        now = utc_now_iso()
        msg_id = new_id("msg")
        record = {
            **data,
            "message_id": msg_id,
            "PK": f"CONTACT#{msg_id}",
            "created_at": now,
        }
        if self.backend == "dynamodb":
            self._table("settings").put_item(Item=_to_dynamo(record))
        else:
            with self._lock:
                self._store["contacts"][msg_id] = record
                self._save_local()
        return record

    def _query_all(self, table_key: str, **query_kwargs) -> List[Dict[str, Any]]:
        tbl = self._table(table_key)
        items: List[Dict[str, Any]] = []
        resp = tbl.query(**query_kwargs)
        items.extend(resp.get("Items", []))
        while "LastEvaluatedKey" in resp:
            resp = tbl.query(ExclusiveStartKey=resp["LastEvaluatedKey"], **query_kwargs)
            items.extend(resp.get("Items", []))
        return items

    def _scan_all(self, table_key: str) -> List[Dict[str, Any]]:
        tbl = self._table(table_key)
        items: List[Dict[str, Any]] = []
        resp = tbl.scan()
        items.extend(resp.get("Items", []))
        while "LastEvaluatedKey" in resp:
            resp = tbl.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
            items.extend(resp.get("Items", []))
        return items
