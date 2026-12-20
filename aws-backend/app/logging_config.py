"""Structured JSON logging compatible with Amazon CloudWatch Logs.

Strictly scrubs passwords, authentication tokens, phone numbers, QR tokens,
and other unnecessary personal information before emitting any log record.
"""
import json
import logging
import re
import sys
import time
from datetime import datetime, timezone
from typing import Any

SENSITIVE_KEYS = {
    "password",
    "password_hash",
    "plain_password",
    "token",
    "id_token",
    "access_token",
    "refresh_token",
    "authorization",
    "secret",
    "client_secret",
    "phone",
    "mobile",
    "qr_token",
    "email",
}

_PHONE_RE = re.compile(r"\+?\d[\d\-\s]{7,14}\d")
_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9\-_\.]+", re.IGNORECASE)


def sanitize_value(value: Any, key: str = "") -> Any:
    if key.lower() in SENSITIVE_KEYS:
        return "[REDACTED]"
    if isinstance(value, dict):
        return {k: sanitize_value(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_value(item) for item in value]
    if isinstance(value, str):
        cleaned = _BEARER_RE.sub("Bearer [REDACTED]", value)
        cleaned = _PHONE_RE.sub("[PHONE_REDACTED]", cleaned)
        return cleaned[:500]
    return value


class CloudWatchJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": sanitize_value(record.getMessage()),
        }
        extra = getattr(record, "structured", None)
        if isinstance(extra, dict):
            payload.update(sanitize_value(extra))
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)[:1000]
        return json.dumps(payload, ensure_ascii=False)


class CloudWatchDirectHandler(logging.Handler):
    """Optional best-effort log shipper to AWS CloudWatch Logs via IAM role.
    Note: AWS App Runner automatically captures stdout JSON logs into CloudWatch.
    """

    def __init__(self, log_group: str, log_stream: str, region: str) -> None:
        super().__init__()
        self.log_group = log_group
        self.log_stream = log_stream
        self.region = region
        self._client = None
        self._ready = False

    def _ensure_stream(self) -> None:
        if self._ready:
            return
        import boto3

        self._client = boto3.client("logs", region_name=self.region)
        try:
            self._client.create_log_group(logGroupName=self.log_group)
        except Exception:
            pass
        try:
            self._client.create_log_stream(logGroupName=self.log_group, logStreamName=self.log_stream)
        except Exception:
            pass
        self._ready = True

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._ensure_stream()
            msg = self.format(record)
            self._client.put_log_events(
                logGroupName=self.log_group,
                logStreamName=self.log_stream,
                logEvents=[{"timestamp": int(time.time() * 1000), "message": msg}],
            )
        except Exception:
            # Never crash API request path if direct CW shipping fails
            pass


def configure_logging(log_group: str = "", log_stream: str = "wedwise-api", region: str = "ap-south-1") -> logging.Logger:
    logger = logging.getLogger("wedwise")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    logger.propagate = False

    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(CloudWatchJsonFormatter())
    logger.addHandler(stdout_handler)

    if log_group:
        cw_handler = CloudWatchDirectHandler(log_group, log_stream, region)
        cw_handler.setFormatter(CloudWatchJsonFormatter())
        logger.addHandler(cw_handler)

    return logger
