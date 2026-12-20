"""Environment & AWS Secrets Manager configuration for WedWise AI FastAPI backend."""
import json
import os
import secrets
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)


def _load_secrets_manager_into_env() -> None:
    """Optionally load JSON key/value secrets from AWS Secrets Manager into os.environ.
    Only fills keys not already set in the environment. Uses IAM role credentials.
    """
    secret_arn = (os.environ.get("AWS_SECRETS_MANAGER_ARN") or "").strip()
    if not secret_arn:
        return
    try:
        import boto3

        region = (os.environ.get("AWS_REGION") or "ap-south-1").strip()
        client = boto3.client("secretsmanager", region_name=region)
        resp = client.get_secret_value(SecretId=secret_arn)
        secret_str = resp.get("SecretString") or ""
        if not secret_str:
            return
        data = json.loads(secret_str)
        if isinstance(data, dict):
            for k, v in data.items():
                if isinstance(k, str) and v is not None and not os.environ.get(k):
                    os.environ[k] = str(v)
    except Exception as exc:
        # Never log secret values; fail visibly so App Runner CloudWatch catches misconfig
        print(f"[WedWise CONFIG ERROR] Failed loading AWS Secrets Manager: {type(exc).__name__}")


_load_secrets_manager_into_env()


class Settings:
    def __init__(self) -> None:
        self.environment: str = (os.environ.get("ENVIRONMENT") or "development").strip().lower()
        self.is_production: bool = self.environment == "production"
        self.host: str = (os.environ.get("HOST") or "0.0.0.0").strip()
        self.port: int = int(os.environ.get("PORT") or "8080")
        self.aws_region: str = (os.environ.get("AWS_REGION") or "ap-south-1").strip()
        self.aws_secrets_manager_arn: str = (os.environ.get("AWS_SECRETS_MANAGER_ARN") or "").strip()

        # Database (Amazon RDS PostgreSQL in production)
        default_db = "" if self.is_production else "sqlite:///./wedwise_dev.db"
        self.database_url: str = (os.environ.get("DATABASE_URL") or default_db).strip()
        self.db_pool_size: int = int(os.environ.get("DB_POOL_SIZE") or "10")
        self.db_max_overflow: int = int(os.environ.get("DB_MAX_OVERFLOW") or "20")

        # Restrictive CORS
        raw_origins = os.environ.get(
            "CORS_ALLOWED_ORIGINS",
            "" if self.is_production else "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        )
        self.cors_allowed_origins: list[str] = [
            o.strip().rstrip("/") for o in raw_origins.split(",") if o.strip() and o.strip() != "*"
        ]

        # Amazon Cognito
        self.cognito_user_pool_id: str = (os.environ.get("COGNITO_USER_POOL_ID") or "").strip()
        self.cognito_app_client_id: str = (os.environ.get("COGNITO_APP_CLIENT_ID") or "").strip()
        self.cognito_app_client_secret: str = (os.environ.get("COGNITO_APP_CLIENT_SECRET") or "").strip()
        self.cognito_region: str = (os.environ.get("COGNITO_REGION") or self.aws_region).strip()

        # Local-only dev auth (strictly disabled in production!)
        self.dev_local_auth: bool = (
            (not self.is_production) and (os.environ.get("DEV_LOCAL_AUTH", "false").lower() == "true")
        )
        self.dev_jwt_secret: str = (os.environ.get("DEV_JWT_SECRET") or "").strip() or (
            "" if self.is_production else secrets.token_urlsafe(32)
        )

        # Amazon S3 (private bucket)
        self.s3_bucket_name: str = (os.environ.get("S3_BUCKET_NAME") or "").strip()
        self.s3_presign_expiry_seconds: int = max(60, min(3600, int(os.environ.get("S3_PRESIGN_EXPIRY_SECONDS") or "900")))
        self.max_upload_bytes: int = int(os.environ.get("MAX_UPLOAD_BYTES") or str(2 * 1024 * 1024))

        # Amazon Bedrock
        self.bedrock_model_id: str = (os.environ.get("BEDROCK_MODEL_ID") or "").strip()
        self.bedrock_region: str = (os.environ.get("BEDROCK_REGION") or "us-east-1").strip()

        # Amazon CloudWatch Logs
        self.cloudwatch_log_group: str = (os.environ.get("CLOUDWATCH_LOG_GROUP") or "").strip()
        self.cloudwatch_log_stream: str = (os.environ.get("CLOUDWATCH_LOG_STREAM") or "wedwise-api").strip()

    @property
    def cognito_configured(self) -> bool:
        return bool(self.cognito_user_pool_id and self.cognito_app_client_id)

    @property
    def s3_configured(self) -> bool:
        return bool(self.s3_bucket_name)

    @property
    def bedrock_configured(self) -> bool:
        return bool(self.bedrock_model_id)

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    def service_status(self) -> dict:
        return {
            "environment": self.environment,
            "database": "postgresql" if self.is_postgres else ("sqlite_dev" if self.database_url.startswith("sqlite") else "unconfigured"),
            "cognito_configured": self.cognito_configured,
            "dev_local_auth": self.dev_local_auth,
            "s3_configured": self.s3_configured,
            "bedrock_configured": self.bedrock_configured,
            "cloudwatch_log_group_configured": bool(self.cloudwatch_log_group),
            "secrets_manager_configured": bool(self.aws_secrets_manager_arn),
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
