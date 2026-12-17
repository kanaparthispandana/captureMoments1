"""Notification abstraction supporting Amazon SNS and local in-app delivery."""

import json
import logging
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger(__name__)


class NotificationService:
    """Dispatches platform notifications to Amazon SNS (when enabled) and persists in-app notifications."""

    def __init__(
        self,
        db,
        backend: str = "local",
        sns_topic_arn: str = "",
        aws_region: str = "ap-south-1",
    ):
        self.db = db
        self.backend = backend
        self.sns_topic_arn = sns_topic_arn
        self.aws_region = aws_region
        self._sns = (
            boto3.client("sns", region_name=self.aws_region)
            if self.backend == "sns" and self.sns_topic_arn
            else None
        )

    def health_check(self) -> Dict[str, Any]:
        if self.backend != "sns":
            return {"backend": self.backend, "status": "ok"}
        if not self._sns or not self.sns_topic_arn:
            return {"backend": "sns", "status": "error", "detail": "SNS_TOPIC_ARN not configured"}
        try:
            self._sns.get_topic_attributes(TopicArn=self.sns_topic_arn)
            return {"backend": "sns", "status": "ok"}
        except (BotoCoreError, ClientError) as exc:
            return {"backend": "sns", "status": "error", "detail": str(exc)}

    def send(
        self,
        user_id: str,
        title: str,
        message: str,
        event_type: str = "general",
        booking_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Persist an in-app notification and optionally publish to Amazon SNS."""
        notif = self.db.create_notification(
            {
                "user_id": user_id,
                "title": title,
                "message": message,
                "event_type": event_type,
                "booking_id": booking_id,
                "metadata": metadata or {},
                "channel": "sns+in_app" if self._sns else "in_app",
            }
        )

        settings = self.db.get_system_settings()
        sns_enabled = settings.get("sns_notifications_enabled", True)
        if self._sns and self.sns_topic_arn and sns_enabled:
            try:
                payload = {
                    "default": message,
                    "user_id": user_id,
                    "event_type": event_type,
                    "booking_id": booking_id or "",
                    "title": title,
                    "message": message,
                }
                self._sns.publish(
                    TopicArn=self.sns_topic_arn,
                    Subject=f"[CaptureMoments] {title}"[:100],
                    Message=json.dumps(payload),
                    MessageAttributes={
                        "event_type": {
                            "DataType": "String",
                            "StringValue": event_type,
                        }
                    },
                )
            except (BotoCoreError, ClientError) as exc:
                logger.warning("SNS publish failed (in-app saved): %s", exc)
        else:
            logger.info("[Notification:%s] %s -> %s", event_type, user_id, title)

        return notif

    def notify_booking_created(
        self,
        booking: Dict[str, Any],
        photographer_user_id: str,
        customer_name: str,
        photographer_name: str,
    ) -> None:
        self.send(
            user_id=photographer_user_id,
            title="New Booking Request",
            message=(
                f"{customer_name} requested {booking.get('category')} photography on "
                f"{booking.get('event_date')} at {booking.get('event_time')} "
                f"in {booking.get('location')}."
            ),
            event_type="booking_requested",
            booking_id=booking["booking_id"],
        )
        self.send(
            user_id=booking["customer_id"],
            title="Booking Request Sent",
            message=(
                f"Your booking request with {photographer_name} for "
                f"{booking.get('event_date')} is now Pending confirmation."
            ),
            event_type="booking_requested",
            booking_id=booking["booking_id"],
        )

    def notify_booking_status_changed(
        self,
        booking: Dict[str, Any],
        new_status: str,
        customer_name: str,
        photographer_name: str,
        photographer_user_id: str,
    ) -> None:
        status_lower = new_status.lower()
        customer_msg = (
            f"Your {booking.get('category')} booking with {photographer_name} on "
            f"{booking.get('event_date')} is now {new_status}."
        )
        photographer_msg = (
            f"Booking {booking['booking_id']} ({customer_name}, "
            f"{booking.get('event_date')}) updated to {new_status}."
        )
        self.send(
            user_id=booking["customer_id"],
            title=f"Booking {new_status}",
            message=customer_msg,
            event_type=f"booking_{status_lower}",
            booking_id=booking["booking_id"],
        )
        self.send(
            user_id=photographer_user_id,
            title=f"Booking {new_status}",
            message=photographer_msg,
            event_type=f"booking_{status_lower}",
            booking_id=booking["booking_id"],
        )

    def notify_photographer_verification(
        self, photographer_user_id: str, status: str, reason: str = ""
    ) -> None:
        if status == "approved":
            title = "Profile Approved"
            msg = "Congratulations! Your photographer profile is verified and live on CaptureMoments."
        else:
            title = "Verification Update"
            msg = f"Your photographer application was {status}." + (
                f" Reason: {reason}" if reason else ""
            )
        self.send(
            user_id=photographer_user_id,
            title=title,
            message=msg,
            event_type=f"photographer_{status}",
        )
