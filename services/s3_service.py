"""Media storage abstraction supporting Amazon S3 and local filesystem fallback."""

from pathlib import Path
from typing import Any, Dict, Tuple
import uuid

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


CONTENT_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "svg": "image/svg+xml",
}


class S3MediaService:
    """Handles validated image uploads to Amazon S3 or local static/uploads directory."""

    def __init__(
        self,
        backend: str = "local",
        bucket_name: str = "",
        upload_prefix: str = "uploads/",
        aws_region: str = "ap-south-1",
        local_upload_dir: str = "static/uploads",
        max_upload_mb: int = 5,
        allowed_extensions: Tuple[str, ...] = ("png", "jpg", "jpeg", "webp", "svg"),
    ):
        self.backend = backend
        self.bucket_name = bucket_name
        self.upload_prefix = upload_prefix.strip("/")
        self.aws_region = aws_region
        self.local_upload_dir = Path(local_upload_dir)
        self.max_upload_bytes = max_upload_mb * 1024 * 1024
        self.allowed_extensions = {ext.lower() for ext in allowed_extensions}
        self._s3 = (
            boto3.client("s3", region_name=self.aws_region)
            if self.backend == "s3"
            else None
        )

    def validate_file(self, file_storage: FileStorage) -> Tuple[bool, str, bytes, str]:
        """Validate filename extension and file size, returning (ok, error, bytes, ext)."""
        if not file_storage or not file_storage.filename:
            return False, "No file selected.", b"", ""
        filename = secure_filename(file_storage.filename)
        if "." not in filename:
            return False, "File must have a valid image extension.", b"", ""
        ext = filename.rsplit(".", 1)[1].lower()
        if ext not in self.allowed_extensions:
            allowed = ", ".join(sorted(self.allowed_extensions))
            return False, f"Unsupported file type '.{ext}'. Allowed: {allowed}.", b"", ""

        data = file_storage.read()
        file_storage.seek(0)
        if not data:
            return False, "Uploaded file is empty.", b"", ""
        if len(data) > self.max_upload_bytes:
            max_mb = self.max_upload_bytes // (1024 * 1024)
            return False, f"File exceeds maximum allowed size of {max_mb} MB.", b"", ""

        # Basic magic-byte check for raster formats
        if ext in ("jpg", "jpeg") and not data[:3] == b"\xff\xd8\xff":
            return False, "Invalid JPEG file header.", b"", ""
        if ext == "png" and not data[:8] == b"\x89PNG\r\n\x1a\n":
            return False, "Invalid PNG file header.", b"", ""

        return True, "", data, ext

    def upload_image(
        self, file_storage: FileStorage, folder: str = "portfolio"
    ) -> Dict[str, Any]:
        """Validate and upload an image, returning URL and storage metadata."""
        ok, err, data, ext = self.validate_file(file_storage)
        if not ok:
            raise ValueError(err)

        safe_folder = secure_filename(folder) or "general"
        object_name = f"{uuid.uuid4().hex}.{ext}"
        parts = [p for p in (self.upload_prefix, safe_folder, object_name) if p]
        key = "/".join(parts)
        content_type = CONTENT_TYPES.get(ext, "application/octet-stream")

        if self.backend == "s3" and self._s3 and self.bucket_name:
            try:
                self._s3.put_object(
                    Bucket=self.bucket_name,
                    Key=key,
                    Body=data,
                    ContentType=content_type,
                )
                url = f"https://{self.bucket_name}.s3.{self.aws_region}.amazonaws.com/{key}"
                return {
                    "url": url,
                    "storage": "s3",
                    "bucket": self.bucket_name,
                    "key": key,
                    "size_bytes": len(data),
                    "content_type": content_type,
                }
            except (BotoCoreError, ClientError) as exc:
                raise RuntimeError(f"S3 upload failed: {exc}") from exc

        # Local static/uploads storage
        dest_dir = self.local_upload_dir / safe_folder
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / object_name
        dest_path.write_bytes(data)
        return {
            "url": f"/static/uploads/{safe_folder}/{object_name}",
            "storage": "local",
            "key": f"{safe_folder}/{object_name}",
            "size_bytes": len(data),
            "content_type": content_type,
        }
