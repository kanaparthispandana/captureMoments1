"""Provision all Amazon DynamoDB tables and GSIs required by CaptureMoments."""

import os
import boto3
from botocore.exceptions import ClientError


AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")
ENDPOINT_URL = os.environ.get("DYNAMODB_ENDPOINT_URL") or None


def create_tables():
    kwargs = {"region_name": AWS_REGION}
    if ENDPOINT_URL:
        kwargs["endpoint_url"] = ENDPOINT_URL
    client = boto3.client("dynamodb", **kwargs)

    table_specs = [
        {
            "TableName": os.environ.get("DYNAMODB_TABLE_USERS", "CaptureMoments_Users"),
            "KeySchema": [{"AttributeName": "PK", "KeyType": "HASH"}],
            "AttributeDefinitions": [
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "email", "AttributeType": "S"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "EmailIndex",
                    "KeySchema": [{"AttributeName": "email", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
        {
            "TableName": os.environ.get("DYNAMODB_TABLE_PHOTOGRAPHERS", "CaptureMoments_Photographers"),
            "KeySchema": [{"AttributeName": "PK", "KeyType": "HASH"}],
            "AttributeDefinitions": [
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "UserIndex",
                    "KeySchema": [{"AttributeName": "user_id", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
        {
            "TableName": os.environ.get("DYNAMODB_TABLE_SERVICES", "CaptureMoments_Services"),
            "KeySchema": [
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
        },
        {
            "TableName": os.environ.get("DYNAMODB_TABLE_AVAILABILITY", "CaptureMoments_Availability"),
            "KeySchema": [
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
        },
        {
            "TableName": os.environ.get("DYNAMODB_TABLE_BOOKINGS", "CaptureMoments_Bookings"),
            "KeySchema": [{"AttributeName": "PK", "KeyType": "HASH"}],
            "AttributeDefinitions": [
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "customer_id", "AttributeType": "S"},
                {"AttributeName": "photographer_id", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
                {"AttributeName": "event_date", "AttributeType": "S"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "CustomerIndex",
                    "KeySchema": [
                        {"AttributeName": "customer_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "PhotographerIndex",
                    "KeySchema": [
                        {"AttributeName": "photographer_id", "KeyType": "HASH"},
                        {"AttributeName": "event_date", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
        },
        {
            "TableName": os.environ.get("DYNAMODB_TABLE_REVIEWS", "CaptureMoments_Reviews"),
            "KeySchema": [
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
                {"AttributeName": "booking_id", "AttributeType": "S"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "BookingReviewIndex",
                    "KeySchema": [{"AttributeName": "booking_id", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
        {
            "TableName": os.environ.get("DYNAMODB_TABLE_NOTIFICATIONS", "CaptureMoments_Notifications"),
            "KeySchema": [
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
        },
        {
            "TableName": os.environ.get("DYNAMODB_TABLE_SETTINGS", "CaptureMoments_Settings"),
            "KeySchema": [{"AttributeName": "PK", "KeyType": "HASH"}],
            "AttributeDefinitions": [{"AttributeName": "PK", "AttributeType": "S"}],
        },
    ]

    created_tables = []
    for spec in table_specs:
        name = spec["TableName"]
        try:
            client.create_table(BillingMode="PAY_PER_REQUEST", **spec)
            print(f"[CREATING] {name}")
            created_tables.append(name)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ResourceInUseException":
                print(f"[EXISTS]  {name}")
            else:
                raise

    if created_tables:
        waiter = client.get_waiter("table_exists")
        for name in created_tables:
            waiter.wait(TableName=name)
            print(f"[ACTIVE]  {name}")


if __name__ == "__main__":
    create_tables()
