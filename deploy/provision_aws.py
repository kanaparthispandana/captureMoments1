"""End-to-end AWS Infrastructure Provisioner for CaptureMoments.

Creates/verifies in the target region (default: ap-south-1):
  1. Amazon DynamoDB (8 tables + GSIs)
  2. Amazon S3 media bucket (CORS + public-read for uploads/*)
  3. Amazon SNS notifications topic
  4. AWS IAM Role & EC2 Instance Profile
  5. EC2 Security Group, Key Pair & Ubuntu 24.04 Instance running Flask + Gunicorn + Nginx

Prerequisites:
  Valid AWS credentials configured via `aws configure`, `aws sso login`,
  or AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY environment variables.
"""

import base64
import importlib.util
import json
import os
from pathlib import Path
import secrets
import sys
import time

import boto3
from botocore.exceptions import ClientError, NoCredentialsError

BASE_DIR = Path(__file__).resolve().parent.parent
DEPLOY_DIR = Path(__file__).resolve().parent

AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")
BEDROCK_REGION = os.environ.get("AWS_BEDROCK_REGION", AWS_REGION)
GITHUB_REPO_URL = os.environ.get(
    "CAPTUREMOMENTS_REPO_URL",
    "https://github.com/kanaparthispandana/captureMoments1.git",
)
INSTANCE_TYPE = os.environ.get("EC2_INSTANCE_TYPE", "t3.micro")
AUTO_SEED_DEMO = os.environ.get("AUTO_SEED_DEMO", "true")


def _load_setup_dynamodb():
    spec = importlib.util.spec_from_file_location(
        "setup_dynamodb", DEPLOY_DIR / "setup-dynamodb.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def ensure_s3_bucket(s3_client, account_id: str, region: str) -> str:
    bucket_name = os.environ.get(
        "S3_BUCKET_NAME", f"capturemoments-media-{account_id}-{region}"
    )
    try:
        s3_client.head_bucket(Bucket=bucket_name)
        print(f"[EXISTS]  S3 Bucket: {bucket_name}")
    except ClientError as exc:
        code = exc.response["Error"].get("Code", "")
        if code in ("404", "NoSuchBucket"):
            create_kwargs = {"Bucket": bucket_name}
            if region != "us-east-1":
                create_kwargs["CreateBucketConfiguration"] = {
                    "LocationConstraint": region
                }
            s3_client.create_bucket(**create_kwargs)
            print(f"[CREATED] S3 Bucket: {bucket_name}")
        else:
            raise

    # Allow bucket policy public-read ONLY for uploads/* while blocking ACLs
    s3_client.put_public_access_block(
        Bucket=bucket_name,
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": True,
            "IgnorePublicAcls": True,
            "BlockPublicPolicy": False,
            "RestrictPublicBuckets": False,
        },
    )

    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "PublicReadUploadsPrefix",
                "Effect": "Allow",
                "Principal": "*",
                "Action": "s3:GetObject",
                "Resource": f"arn:aws:s3:::{bucket_name}/uploads/*",
            }
        ],
    }
    s3_client.put_bucket_policy(Bucket=bucket_name, Policy=json.dumps(policy))
    s3_client.put_bucket_cors(
        Bucket=bucket_name,
        CORSConfiguration={
            "CORSRules": [
                {
                    "AllowedHeaders": ["*"],
                    "AllowedMethods": ["GET", "PUT", "POST", "HEAD"],
                    "AllowedOrigins": ["*"],
                    "MaxAgeSeconds": 3000,
                }
            ]
        },
    )
    return bucket_name


def ensure_sns_topic(sns_client) -> str:
    topic_name = os.environ.get("SNS_TOPIC_NAME", "capturemoments-notifications")
    resp = sns_client.create_topic(Name=topic_name)
    arn = resp["TopicArn"]
    print(f"[READY]   SNS Topic: {arn}")
    return arn


def ensure_iam_instance_profile(
    iam_client, region: str, account_id: str, bucket_name: str, sns_arn: str
) -> str:
    role_name = "CaptureMomentsEC2Role"
    profile_name = "CaptureMomentsEC2Profile"

    trust_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"Service": "ec2.amazonaws.com"},
                "Action": "sts:AssumeRole",
            }
        ],
    }

    try:
        iam_client.get_role(RoleName=role_name)
        print(f"[EXISTS]  IAM Role: {role_name}")
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "NoSuchEntity":
            iam_client.create_role(
                RoleName=role_name,
                AssumeRolePolicyDocument=json.dumps(trust_policy),
                Description="Least-privilege role for CaptureMoments EC2 instance",
            )
            print(f"[CREATED] IAM Role: {role_name}")
        else:
            raise

    inline_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "CaptureMomentsDynamoDB",
                "Effect": "Allow",
                "Action": [
                    "dynamodb:BatchGetItem",
                    "dynamodb:BatchWriteItem",
                    "dynamodb:DeleteItem",
                    "dynamodb:DescribeTable",
                    "dynamodb:GetItem",
                    "dynamodb:PutItem",
                    "dynamodb:Query",
                    "dynamodb:Scan",
                    "dynamodb:UpdateItem",
                ],
                "Resource": [
                    f"arn:aws:dynamodb:{region}:{account_id}:table/CaptureMoments_*",
                    f"arn:aws:dynamodb:{region}:{account_id}:table/CaptureMoments_*/index/*",
                ],
            },
            {
                "Sid": "CaptureMomentsS3",
                "Effect": "Allow",
                "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"],
                "Resource": [
                    f"arn:aws:s3:::{bucket_name}",
                    f"arn:aws:s3:::{bucket_name}/*",
                ],
            },
            {
                "Sid": "CaptureMomentsSNS",
                "Effect": "Allow",
                "Action": ["sns:Publish"],
                "Resource": sns_arn,
            },
            {
                "Sid": "CaptureMomentsBedrock",
                "Effect": "Allow",
                "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                "Resource": "*",
            },
        ],
    }

    iam_client.put_role_policy(
        RoleName=role_name,
        PolicyName="CaptureMomentsAppPolicy",
        PolicyDocument=json.dumps(inline_policy),
    )

    try:
        iam_client.get_instance_profile(InstanceProfileName=profile_name)
        print(f"[EXISTS]  Instance Profile: {profile_name}")
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "NoSuchEntity":
            iam_client.create_instance_profile(InstanceProfileName=profile_name)
            iam_client.add_role_to_instance_profile(
                InstanceProfileName=profile_name, RoleName=role_name
            )
            print(f"[CREATED] Instance Profile: {profile_name}")
            time.sleep(10)  # Wait for IAM eventual consistency
        else:
            raise
    return profile_name


def get_latest_ubuntu_ami(ec2_client) -> str:
    resp = ec2_client.describe_images(
        Owners=["099720109477"],  # Canonical
        Filters=[
            {
                "Name": "name",
                "Values": ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"],
            },
            {"Name": "state", "Values": ["available"]},
        ],
    )
    images = sorted(resp["Images"], key=lambda x: x["CreationDate"], reverse=True)
    if not images:
        raise RuntimeError("Could not locate Ubuntu 24.04 LTS AMI.")
    ami_id = images[0]["ImageId"]
    print(f"[AMI]     {ami_id} ({images[0]['Name']})")
    return ami_id


def ensure_security_group(ec2_client) -> str:
    sg_name = "capturemoments-web-sg"
    vpcs = ec2_client.describe_vpcs(Filters=[{"Name": "isDefault", "Values": ["true"]}])["Vpcs"]
    if not vpcs:
        vpcs = ec2_client.describe_vpcs()["Vpcs"]
    if not vpcs:
        raise RuntimeError("No VPC found in target AWS region.")
    vpc_id = vpcs[0]["VpcId"]

    existing = ec2_client.describe_security_groups(
        Filters=[
            {"Name": "group-name", "Values": [sg_name]},
            {"Name": "vpc-id", "Values": [vpc_id]},
        ]
    )["SecurityGroups"]
    if existing:
        sg_id = existing[0]["GroupId"]
        print(f"[EXISTS]  Security Group: {sg_id}")
        return sg_id

    sg_id = ec2_client.create_security_group(
        GroupName=sg_name,
        Description="CaptureMoments HTTP/HTTPS/SSH access",
        VpcId=vpc_id,
    )["GroupId"]
    ec2_client.authorize_security_group_ingress(
        GroupId=sg_id,
        IpPermissions=[
            {
                "IpProtocol": "tcp",
                "FromPort": 80,
                "ToPort": 80,
                "IpRanges": [{"CidrIp": "0.0.0.0/0", "Description": "HTTP"}],
            },
            {
                "IpProtocol": "tcp",
                "FromPort": 443,
                "ToPort": 443,
                "IpRanges": [{"CidrIp": "0.0.0.0/0", "Description": "HTTPS"}],
            },
            {
                "IpProtocol": "tcp",
                "FromPort": 22,
                "ToPort": 22,
                "IpRanges": [{"CidrIp": "0.0.0.0/0", "Description": "SSH"}],
            },
        ],
    )
    print(f"[CREATED] Security Group: {sg_id}")
    return sg_id


def ensure_key_pair(ec2_client) -> str:
    key_name = os.environ.get("EC2_KEY_NAME", "capturemoments-ec2-key")
    key_file = DEPLOY_DIR / f"{key_name}.pem"
    try:
        ec2_client.describe_key_pairs(KeyNames=[key_name])
        print(f"[EXISTS]  EC2 KeyPair: {key_name}")
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "InvalidKeyPair.NotFound":
            kp = ec2_client.create_key_pair(KeyName=key_name)
            key_file.write_text(kp["KeyMaterial"], encoding="utf-8")
            print(f"[CREATED] EC2 KeyPair saved to {key_file}")
        else:
            raise
    return key_name


def build_user_data(
    region: str, bedrock_region: str, bucket_name: str, sns_arn: str
) -> str:
    secret_key = secrets.token_urlsafe(48)
    env_block = f"""FLASK_ENV=production
FLASK_DEBUG=false
SECRET_KEY={secret_key}
PORT=5000
SESSION_COOKIE_SECURE=false
STORAGE_BACKEND=dynamodb
AUTO_SEED_DEMO={AUTO_SEED_DEMO}
AWS_REGION={region}
DYNAMODB_TABLE_USERS=CaptureMoments_Users
DYNAMODB_TABLE_PHOTOGRAPHERS=CaptureMoments_Photographers
DYNAMODB_TABLE_SERVICES=CaptureMoments_Services
DYNAMODB_TABLE_AVAILABILITY=CaptureMoments_Availability
DYNAMODB_TABLE_BOOKINGS=CaptureMoments_Bookings
DYNAMODB_TABLE_REVIEWS=CaptureMoments_Reviews
DYNAMODB_TABLE_NOTIFICATIONS=CaptureMoments_Notifications
DYNAMODB_TABLE_SETTINGS=CaptureMoments_Settings
MEDIA_BACKEND=s3
S3_BUCKET_NAME={bucket_name}
S3_UPLOAD_PREFIX=uploads/
MAX_UPLOAD_MB=5
NOTIFICATION_BACKEND=sns
SNS_TOPIC_ARN={sns_arn}
AI_PROVIDER=bedrock
AWS_BEDROCK_MODEL_ID=anthropic.claude-3-haiku-20240307-v1:0
AWS_BEDROCK_REGION={bedrock_region}
DEFAULT_ADMIN_EMAIL=admin@capturemoments.ai
DEFAULT_ADMIN_PASSWORD=Admin@Capture2026!
"""
    script = f"""#!/bin/bash
set -euxo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get -o DPkg::Lock::Timeout=60 update -y
apt-get -o DPkg::Lock::Timeout=60 install -y git python3-venv python3-pip nginx
rm -rf /opt/capturemoments
git clone {GITHUB_REPO_URL} /opt/capturemoments
cat <<'ENVEOF' > /opt/capturemoments/.env
{env_block}ENVEOF
chown -R ubuntu:www-data /opt/capturemoments
chmod 640 /opt/capturemoments/.env
chmod +x /opt/capturemoments/deploy/ec2-user-data.sh
bash /opt/capturemoments/deploy/ec2-user-data.sh
"""
    return base64.b64encode(script.encode("utf-8")).decode("utf-8")


def launch_or_reuse_ec2(
    ec2_client,
    ami_id: str,
    sg_id: str,
    key_name: str,
    profile_name: str,
    user_data_b64: str,
) -> dict:
    existing = ec2_client.describe_instances(
        Filters=[
            {"Name": "tag:Name", "Values": ["CaptureMoments-Prod"]},
            {"Name": "instance-state-name", "Values": ["pending", "running"]},
        ]
    )["Reservations"]
    if existing and existing[0]["Instances"]:
        inst = existing[0]["Instances"][0]
        print(f"[EXISTS]  EC2 Instance: {inst['InstanceId']} ({inst.get('PublicIpAddress', 'pending')})")
        return inst

    resp = ec2_client.run_instances(
        ImageId=ami_id,
        InstanceType=INSTANCE_TYPE,
        MinCount=1,
        MaxCount=1,
        KeyName=key_name,
        SecurityGroupIds=[sg_id],
        IamInstanceProfile={"Name": profile_name},
        UserData=user_data_b64,
        TagSpecifications=[
            {
                "ResourceType": "instance",
                "Tags": [{"Key": "Name", "Value": "CaptureMoments-Prod"}],
            }
        ],
    )
    instance_id = resp["Instances"][0]["InstanceId"]
    print(f"[CREATED] Launching EC2 Instance: {instance_id} ...")

    waiter = ec2_client.get_waiter("instance_running")
    waiter.wait(InstanceIds=[instance_id])

    desc = ec2_client.describe_instances(InstanceIds=[instance_id])["Reservations"][0][
        "Instances"
    ][0]
    return desc


def main():
    try:
        sts = boto3.client("sts", region_name=AWS_REGION)
        identity = sts.get_caller_identity()
    except NoCredentialsError:
        print(
            "ERROR: No AWS credentials found. Run `aws configure` or set "
            "AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY before running this script.",
            file=sys.stderr,
        )
        sys.exit(1)

    account_id = identity["Account"]
    print(f"Authenticated AWS Account: {account_id} | Region: {AWS_REGION}")

    os.environ["AWS_REGION"] = AWS_REGION
    _load_setup_dynamodb().create_tables()

    s3_client = boto3.client("s3", region_name=AWS_REGION)
    sns_client = boto3.client("sns", region_name=AWS_REGION)
    iam_client = boto3.client("iam")
    ec2_client = boto3.client("ec2", region_name=AWS_REGION)

    bucket_name = ensure_s3_bucket(s3_client, account_id, AWS_REGION)
    sns_arn = ensure_sns_topic(sns_client)
    profile_name = ensure_iam_instance_profile(
        iam_client, AWS_REGION, account_id, bucket_name, sns_arn
    )
    ami_id = get_latest_ubuntu_ami(ec2_client)
    sg_id = ensure_security_group(ec2_client)
    key_name = ensure_key_pair(ec2_client)
    user_data_b64 = build_user_data(AWS_REGION, BEDROCK_REGION, bucket_name, sns_arn)
    instance = launch_or_reuse_ec2(
        ec2_client, ami_id, sg_id, key_name, profile_name, user_data_b64
    )

    outputs = {
        "aws_account_id": account_id,
        "region": AWS_REGION,
        "s3_bucket": bucket_name,
        "sns_topic_arn": sns_arn,
        "iam_instance_profile": profile_name,
        "ec2_instance_id": instance["InstanceId"],
        "public_ip": instance.get("PublicIpAddress"),
        "public_dns": instance.get("PublicDnsName"),
        "app_url": f"http://{instance.get('PublicIpAddress')}",
    }
    out_path = DEPLOY_DIR / "aws-outputs.json"
    out_path.write_text(json.dumps(outputs, indent=2), encoding="utf-8")
    print("\n=== AWS Provisioning Complete ===")
    print(json.dumps(outputs, indent=2))


if __name__ == "__main__":
    main()
