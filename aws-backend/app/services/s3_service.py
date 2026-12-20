"""Amazon S3 private object storage service using short-lived presigned URLs."""
import secrets
from pathlib import Path

from ..config import get_settings
from .auth_service import ServiceNotConfiguredError

ALLOWED_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/svg+xml": ".svg",
}


def _s3_client():
    s = get_settings()
    if not s.s3_configured:
        raise ServiceNotConfiguredError(
            "S3_NOT_CONFIGURED",
            "Amazon S3 is not configured. Set S3_BUCKET_NAME and attach an IAM role with scoped s3:PutObject / s3:GetObject permissions.",
        )
    import boto3

    return boto3.client("s3", region_name=s.aws_region)


def validate_image_signature(raw: bytes, content_type: str) -> str:
    if len(raw) > get_settings().max_upload_bytes:
        raise ValueError("File exceeds maximum allowed size (2 MB).")
    if content_type not in ALLOWED_TYPES:
        raise ValueError("Unsupported file type.")
    if content_type == "image/png" and not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("File bytes do not match PNG signature.")
    if content_type == "image/jpeg" and not raw.startswith(b"\xff\xd8\xff"):
        raise ValueError("File bytes do not match JPEG signature.")
    if content_type == "image/gif" and not (raw.startswith(b"GIF87a") or raw.startswith(b"GIF89a")):
        raise ValueError("File bytes do not match GIF signature.")
    if content_type == "image/webp" and not (len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"):
        raise ValueError("File bytes do not match WEBP signature.")
    return ALLOWED_TYPES[content_type]


def build_gift_key(wedding_id: int, filename: str, content_type: str) -> str:
    if content_type not in ("image/png", "image/jpeg", "image/webp", "image/gif"):
        raise ValueError("Gift images must be PNG, JPEG, WEBP, or GIF.")
    ext = ALLOWED_TYPES[content_type]
    safe_stem = "".join(ch for ch in Path(filename).stem.lower() if ch.isalnum() or ch in ("-", "_"))[:32] or "gift"
    return f"weddings/{wedding_id}/gifts/{secrets.token_hex(12)}-{safe_stem}{ext}"


def build_qr_key(wedding_id: int, registration_id: str) -> str:
    safe_rid = "".join(ch for ch in registration_id.upper() if ch.isalnum() or ch == "-")
    return f"weddings/{wedding_id}/qr/{safe_rid}.svg"


def create_presigned_upload(wedding_id: int, filename: str, content_type: str, file_size_bytes: int) -> dict:
    s = get_settings()
    if file_size_bytes > s.max_upload_bytes or file_size_bytes < 1:
        raise ValueError("File size must be between 1 byte and 2 MB.")
    key = build_gift_key(wedding_id, filename, content_type)
    client = _s3_client()
    url = client.generate_presigned_url(
        ClientMethod="put_object",
        Params={
            "Bucket": s.s3_bucket_name,
            "Key": key,
            "ContentType": content_type,
        },
        ExpiresIn=s.s3_presign_expiry_seconds,
    )
    return {
        "upload_url": url,
        "s3_key": key,
        "content_type": content_type,
        "expires_in": s.s3_presign_expiry_seconds,
    }


def create_presigned_download(s3_key: str | None) -> str | None:
    if not s3_key:
        return None
    s = get_settings()
    if not s.s3_configured:
        return None
    try:
        client = _s3_client()
        return client.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": s.s3_bucket_name, "Key": s3_key},
            ExpiresIn=s.s3_presign_expiry_seconds,
        )
    except Exception:
        return None


def put_private_object(s3_key: str, data: bytes, content_type: str) -> str:
    s = get_settings()
    client = _s3_client()
    client.put_object(
        Bucket=s.s3_bucket_name,
        Key=s3_key,
        Body=data,
        ContentType=content_type,
        ServerSideEncryption="AES256",
    )
    return s3_key
