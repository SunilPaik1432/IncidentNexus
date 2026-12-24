import hashlib
import hmac
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import bcrypt
import jwt
from app.core.config import get_settings


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(
    subject: str,
    role: str,
    email: str,
    full_name: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a signed JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.JWT_EXPIRE_MINUTES))
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "email": email,
        "name": full_name,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])


def compute_webhook_signature(secret: str, timestamp: str, body: bytes) -> str:
    """Compute HMAC-SHA256 signature over '<timestamp>.<body>'."""
    message = timestamp.encode("utf-8") + b"." + body
    digest = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_webhook_signature(
    signature_header: Optional[str],
    timestamp_header: Optional[str],
    body: bytes,
) -> tuple[bool, str]:
    """Validate HMAC-SHA256 webhook signature and timestamp freshness."""
    settings = get_settings()
    if not signature_header or not timestamp_header:
        return False, "Missing signature or timestamp header"

    try:
        ts_int = int(timestamp_header)
    except ValueError:
        return False, "Invalid timestamp format"

    now_ts = int(time.time())
    if abs(now_ts - ts_int) > settings.WEBHOOK_MAX_SKEW_SECONDS:
        return False, "Webhook timestamp outside allowed skew window"

    expected = compute_webhook_signature(settings.WEBHOOK_SECRET, timestamp_header, body)
    if not hmac.compare_digest(expected, signature_header.strip()):
        return False, "Invalid webhook signature"

    return True, "ok"
