import json
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from retailedge_api.config import Settings

CORS_FILE = Path(__file__).resolve().parents[3] / "infra" / "s3-cors.json"


def create_s3_client(settings: Settings) -> Any:
    local = bool(settings.s3_endpoint_url)
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url or None,
        region_name=settings.aws_region,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=settings.aws_secret_access_key.get_secret_value() or None,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path" if local else "virtual"},
        ),
    )


def ensure_bucket(client: Any, bucket: str) -> None:
    """Create the bucket if missing and apply infra/s3-cors.json. Safe to re-run."""
    try:
        client.head_bucket(Bucket=bucket)
    except ClientError as error:
        if error.response["Error"]["Code"] not in {"404", "NoSuchBucket"}:
            raise
        client.create_bucket(
            Bucket=bucket,
            CreateBucketConfiguration={"LocationConstraint": client.meta.region_name},
        )
    client.put_bucket_cors(Bucket=bucket, CORSConfiguration=json.loads(CORS_FILE.read_text()))


if __name__ == "__main__":
    settings = Settings()
    ensure_bucket(create_s3_client(settings), settings.s3_bucket)
