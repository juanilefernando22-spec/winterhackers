"""Amazon Cognito authentication & JWT verification service.

Security guarantees:
  - In production (or when COGNITO_USER_POOL_ID + COGNITO_APP_CLIENT_ID are set),
    all authentication goes directly through Amazon Cognito with RS256 JWKS verification.
  - Zero passwords are ever stored in PostgreSQL/RDS for Cognito accounts.
  - When Cognito is NOT configured and DEV_LOCAL_AUTH is false, endpoints return
    503 COGNITO_NOT_CONFIGURED honestly — never faking a live Cognito connection.
  - When ENVIRONMENT=development and DEV_LOCAL_AUTH=true, a local PBKDF2 + HS256 JWT
    mode is available strictly for offline development and automated pytest runs.
"""
import base64
import hashlib
import hmac
import secrets
import time
from typing import Any

import httpx
from jose import JWTError, jwt

from ..config import get_settings

PBKDF2_ITERATIONS = 260_000
_jwks_cache: dict[str, Any] = {"url": "", "keys": [], "fetched_at": 0.0}


class ServiceNotConfiguredError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class AuthError(RuntimeError):
    pass


def hash_dev_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_dev_password(password: str, stored_hash: str | None) -> bool:
    if not stored_hash:
        return False
    try:
        scheme, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iter_str))
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def _secret_hash(username: str) -> str | None:
    s = get_settings()
    if not s.cognito_app_client_secret:
        return None
    msg = (username + s.cognito_app_client_id).encode("utf-8")
    digest = hmac.new(s.cognito_app_client_secret.encode("utf-8"), msg, hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def _cognito_client():
    import boto3

    s = get_settings()
    if not s.cognito_configured:
        raise ServiceNotConfiguredError(
            "COGNITO_NOT_CONFIGURED",
            "Amazon Cognito is not configured. Set COGNITO_USER_POOL_ID and COGNITO_APP_CLIENT_ID.",
        )
    return boto3.client("cognito-idp", region_name=s.cognito_region)


def ensure_auth_mode() -> str:
    """Return 'cognito' or 'dev_local', or raise ServiceNotConfiguredError."""
    s = get_settings()
    if s.cognito_configured:
        return "cognito"
    if s.dev_local_auth and not s.is_production:
        return "dev_local"
    raise ServiceNotConfiguredError(
        "COGNITO_NOT_CONFIGURED",
        "Amazon Cognito is not configured. Set COGNITO_USER_POOL_ID and COGNITO_APP_CLIENT_ID (or enable DEV_LOCAL_AUTH=true only in local development).",
    )


def cognito_register_user(email: str, password: str, full_name: str, role: str, wedding_id: int | None = None) -> str:
    """Create a user in Amazon Cognito, set password permanently, assign group, return cognito sub."""
    s = get_settings()
    client = _cognito_client()
    attrs = [
        {"Name": "email", "Value": email},
        {"Name": "email_verified", "Value": "true"},
        {"Name": "name", "Value": full_name[:120]},
        {"Name": "custom:role", "Value": role},
    ]
    if wedding_id is not None:
        attrs.append({"Name": "custom:wedding_id", "Value": str(wedding_id)})
    try:
        resp = client.admin_create_user(
            UserPoolId=s.cognito_user_pool_id,
            Username=email,
            UserAttributes=attrs,
            MessageAction="SUPPRESS",
        )
        client.admin_set_user_password(
            UserPoolId=s.cognito_user_pool_id,
            Username=email,
            Password=password,
            Permanent=True,
        )
        # Assign Cognito group ('organiser' or 'guest') if group exists
        try:
            client.admin_add_user_to_group(
                UserPoolId=s.cognito_user_pool_id,
                Username=email,
                GroupName=role,
            )
        except client.exceptions.ResourceNotFoundException:
            pass
        user_attrs = {a["Name"]: a["Value"] for a in resp["User"].get("Attributes", [])}
        return user_attrs.get("sub") or resp["User"]["Username"]
    except client.exceptions.UsernameExistsException as exc:
        raise AuthError("An account with this email already exists.") from exc
    except Exception as exc:
        raise AuthError(f"Cognito registration failed: {type(exc).__name__}") from exc


def cognito_update_wedding_attr(email: str, wedding_id: int) -> None:
    s = get_settings()
    client = _cognito_client()
    try:
        client.admin_update_user_attributes(
            UserPoolId=s.cognito_user_pool_id,
            Username=email,
            UserAttributes=[{"Name": "custom:wedding_id", "Value": str(wedding_id)}],
        )
    except Exception:
        pass


def cognito_login(email: str, password: str) -> dict[str, Any]:
    s = get_settings()
    client = _cognito_client()
    params = {"USERNAME": email, "PASSWORD": password}
    sh = _secret_hash(email)
    if sh:
        params["SECRET_HASH"] = sh
    try:
        resp = client.initiate_auth(
            AuthFlow="USER_PASSWORD_AUTH",
            ClientId=s.cognito_app_client_id,
            AuthParameters=params,
        )
        res = resp.get("AuthenticationResult") or {}
        id_token = res.get("IdToken")
        if not id_token:
            raise AuthError("Cognito did not return an ID token.")
        return {
            "id_token": id_token,
            "access_token": res.get("AccessToken", ""),
            "refresh_token": res.get("RefreshToken", ""),
            "expires_in": res.get("ExpiresIn", 3600),
            "auth_provider": "cognito",
        }
    except AuthError:
        raise
    except Exception as exc:
        raise AuthError("Invalid email or password.") from exc


def cognito_global_sign_out(access_token: str) -> None:
    if not access_token:
        return
    try:
        client = _cognito_client()
        client.global_sign_out(AccessToken=access_token)
    except Exception:
        pass


def _fetch_jwks(jwks_url: str) -> list[dict[str, Any]]:
    now = time.time()
    if _jwks_cache["url"] == jwks_url and _jwks_cache["keys"] and (now - _jwks_cache["fetched_at"]) < 3600:
        return _jwks_cache["keys"]
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(jwks_url)
        resp.raise_for_status()
        keys = resp.json().get("keys", [])
    _jwks_cache["url"] = jwks_url
    _jwks_cache["keys"] = keys
    _jwks_cache["fetched_at"] = now
    return keys


def verify_cognito_jwt(token: str) -> dict[str, Any]:
    s = get_settings()
    if not s.cognito_configured:
        raise ServiceNotConfiguredError("COGNITO_NOT_CONFIGURED", "Amazon Cognito is not configured.")
    issuer = f"https://cognito-idp.{s.cognito_region}.amazonaws.com/{s.cognito_user_pool_id}"
    jwks_url = f"{issuer}/.well-known/jwks.json"
    try:
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        keys = _fetch_jwks(jwks_url)
        key = next((k for k in keys if k.get("kid") == kid), None)
        if not key:
            _jwks_cache["fetched_at"] = 0.0
            key = next((k for k in _fetch_jwks(jwks_url) if k.get("kid") == kid), None)
        if not key:
            raise AuthError("Unknown token signing key.")
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=s.cognito_app_client_id,
            issuer=issuer,
            options={"verify_at_hash": False},
        )
        groups = claims.get("cognito:groups") or []
        role = claims.get("custom:role") or ("organiser" if "organiser" in groups else ("guest" if "guest" in groups else ""))
        return {
            "sub": claims["sub"],
            "role": role,
            "email": claims.get("email", ""),
            "wedding_id": int(claims["custom:wedding_id"]) if claims.get("custom:wedding_id") else None,
            "provider": "cognito",
        }
    except AuthError:
        raise
    except JWTError as exc:
        raise AuthError("Invalid or expired Cognito token.") from exc


def mint_dev_jwt(sub: str, role: str, email: str, wedding_id: int | None = None) -> str:
    s = get_settings()
    if s.is_production or not s.dev_local_auth:
        raise RuntimeError("Dev tokens are strictly disabled outside local development.")
    now = int(time.time())
    payload = {
        "sub": sub,
        "role": role,
        "email": email,
        "wedding_id": wedding_id,
        "iat": now,
        "exp": now + 86400,
        "provider": "dev_local",
    }
    return jwt.encode(payload, s.dev_jwt_secret, algorithm="HS256")


def verify_bearer_token(token: str) -> dict[str, Any]:
    if not token:
        raise AuthError("Missing authentication token.")
    mode = ensure_auth_mode()
    if mode == "cognito":
        return verify_cognito_jwt(token)
    s = get_settings()
    try:
        payload = jwt.decode(token, s.dev_jwt_secret, algorithms=["HS256"])
        return {
            "sub": payload["sub"],
            "role": payload.get("role", ""),
            "email": payload.get("email", ""),
            "wedding_id": payload.get("wedding_id"),
            "provider": "dev_local",
        }
    except JWTError as exc:
        raise AuthError("Invalid or expired token.") from exc
