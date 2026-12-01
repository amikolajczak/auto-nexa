import json
import logging
import mimetypes
import uuid
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Extensions are derived from the validated content type, never from the client's filename.
_EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


class InvalidObjectKey(ValueError):
    """The key would resolve outside the storage root."""


class StorageService:
    """Object storage abstraction.

    - local: files on disk, served by API at /api/media/...
    - s3: MinIO / AWS S3 via boto3 (optional when registry allows pulling MinIO)
    """

    def ensure_bucket(self) -> None:
        raise NotImplementedError

    def build_object_key(self, listing_id: int, content_type: str) -> str:
        """Server-generated key: no client-controlled path segments or filenames."""
        return f"listings/{listing_id}/{uuid.uuid4().hex}{_EXTENSIONS.get(content_type, '')}"

    def presign_put(self, object_key: str, content_type: str) -> str:
        raise NotImplementedError

    def public_url(self, object_key: str) -> str:
        raise NotImplementedError

    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> None:
        raise NotImplementedError

    def delete_object(self, object_key: str) -> None:
        raise NotImplementedError

    def health(self) -> bool:
        raise NotImplementedError

    def resolve_local_path(self, object_key: str) -> Path | None:
        return None


class LocalStorageService(StorageService):
    def __init__(self, root: Path | None = None) -> None:
        self.settings = get_settings()
        self.root = (root or Path(self.settings.local_storage_dir)).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def ensure_bucket(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        logger.info('"local_storage_ready","dir":"%s"', self.root)

    def _path(self, object_key: str) -> Path:
        path = (self.root / object_key).resolve()
        # Path-aware containment check. A string prefix check would accept siblings such as
        # /data/uploads_old for a root of /data/uploads.
        if not path.is_relative_to(self.root):
            raise InvalidObjectKey(object_key)
        return path

    def resolve_local_path(self, object_key: str) -> Path | None:
        """Existing file for the key, or None if it is missing or outside the storage root."""
        try:
            path = self._path(object_key)
        except InvalidObjectKey:
            logger.warning('"invalid_object_key","key":%s', json.dumps(object_key))
            return None
        return path if path.is_file() else None

    def public_url(self, object_key: str) -> str:
        base = self.settings.api_public_url.rstrip("/")
        return f"{base}/api/media/{object_key}"

    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> None:
        path = self._path(object_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        # store content type sidecar for serving
        path.with_suffix(path.suffix + ".ctype").write_text(content_type, encoding="utf-8")

    def delete_object(self, object_key: str) -> None:
        path = self._path(object_key)
        if path.exists():
            path.unlink()
        ctype = path.with_suffix(path.suffix + ".ctype")
        if ctype.exists():
            ctype.unlink()

    def presign_put(self, object_key: str, content_type: str) -> str:
        # Local mode: client uploads via multipart API instead of presigned PUT
        raise NotImplementedError("Presigned upload is only available with STORAGE_BACKEND=s3")

    def health(self) -> bool:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            probe = self.root / ".health"
            probe.write_text("ok", encoding="utf-8")
            return True
        except OSError:
            return False

    def content_type_for(self, object_key: str) -> str:
        path = self._path(object_key)
        ctype_file = path.with_suffix(path.suffix + ".ctype")
        if ctype_file.exists():
            return ctype_file.read_text(encoding="utf-8").strip()
        guessed, _ = mimetypes.guess_type(object_key)
        return guessed or "application/octet-stream"


class S3StorageService(StorageService):
    def __init__(self) -> None:
        import boto3
        from botocore.client import Config

        self.settings = get_settings()
        self._client = boto3.client(
            "s3",
            endpoint_url=self.settings.s3_endpoint_url,
            aws_access_key_id=self.settings.s3_access_key,
            aws_secret_access_key=self.settings.s3_secret_key,
            region_name=self.settings.s3_region,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )
        self._public_client = boto3.client(
            "s3",
            endpoint_url=self.settings.s3_public_endpoint_url,
            aws_access_key_id=self.settings.s3_access_key,
            aws_secret_access_key=self.settings.s3_secret_key,
            region_name=self.settings.s3_region,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )

    def ensure_bucket(self) -> None:
        import json
        import time

        from botocore.exceptions import ClientError

        bucket = self.settings.s3_bucket
        last_error: Exception | None = None
        for attempt in range(1, 16):
            try:
                try:
                    self._client.head_bucket(Bucket=bucket)
                except ClientError:
                    self._client.create_bucket(Bucket=bucket)
                    logger.info('"created_bucket","bucket":"%s"', bucket)
                policy = {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Principal": {"AWS": ["*"]},
                            "Action": ["s3:GetObject"],
                            "Resource": [f"arn:aws:s3:::{bucket}/*"],
                        }
                    ],
                }
                try:
                    self._client.put_bucket_policy(Bucket=bucket, Policy=json.dumps(policy))
                except ClientError as exc:
                    logger.warning('"bucket_policy_skipped","error":"%s"', exc)
                return
            except Exception as exc:
                last_error = exc
                logger.warning('"minio_wait","attempt":%s,"error":"%s"', attempt, exc)
                time.sleep(2)
        raise RuntimeError(f"MinIO/S3 not ready after retries: {last_error}")

    def public_url(self, object_key: str) -> str:
        base = self.settings.s3_public_endpoint_url.rstrip("/")
        return f"{base}/{self.settings.s3_bucket}/{object_key}"

    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> None:
        self._client.put_object(
            Bucket=self.settings.s3_bucket,
            Key=object_key,
            Body=data,
            ContentType=content_type,
        )

    def delete_object(self, object_key: str) -> None:
        self._client.delete_object(Bucket=self.settings.s3_bucket, Key=object_key)

    def presign_put(self, object_key: str, content_type: str) -> str:
        return self._public_client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self.settings.s3_bucket,
                "Key": object_key,
                "ContentType": content_type,
            },
            ExpiresIn=self.settings.s3_presign_expire_seconds,
        )

    def health(self) -> bool:
        from botocore.exceptions import ClientError

        try:
            self._client.head_bucket(Bucket=self.settings.s3_bucket)
            return True
        except ClientError:
            return False


@lru_cache
def get_storage() -> StorageService:
    settings = get_settings()
    if settings.storage_backend.lower() == "s3":
        logger.info('"storage_backend","value":"s3"')
        return S3StorageService()
    logger.info('"storage_backend","value":"local"')
    return LocalStorageService()
