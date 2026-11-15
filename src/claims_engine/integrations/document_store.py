"""S3-backed storage for claim attachments."""
from __future__ import annotations

import boto3

from ..core.config import get_settings


class DocumentStore:
    def __init__(self, bucket: str | None = None) -> None:
        self.bucket = bucket or get_settings().attachment_bucket
        self._s3 = boto3.client("s3")

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self._s3.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            ServerSideEncryption="aws:kms",
        )

    def get(self, key: str) -> bytes:
        response = self._s3.get_object(Bucket=self.bucket, Key=key)
        return response["Body"].read()

    def presigned_url(self, key: str, expires_s: int = 300) -> str:
        return self._s3.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=expires_s
        )
