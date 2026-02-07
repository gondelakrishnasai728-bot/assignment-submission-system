import functools
from datetime import datetime, timedelta
from typing import Callable, Iterable, Optional

import bcrypt
import jwt
from flask import current_app, request


def hash_password(plain_password: str) -> bytes:
    """Hash password using bcrypt with a secure work factor."""
    if not isinstance(plain_password, str) or not plain_password:
        raise ValueError("Password must be a non-empty string")
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())


def verify_password(plain_password: str, password_hash: bytes) -> bool:
    """Verify a password against its bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash)
    except ValueError:
        # In case stored hash is malformed
        return False


def create_jwt_token(user_id: int, role: str, college_id: str) -> str:
    """Create a signed JWT for the authenticated user."""
    cfg = current_app.config
    exp_minutes = cfg.get("JWT_EXPIRATION_MINUTES", 60)
    payload = {
        "sub": str(user_id),
        "role": role,
        "college_id": college_id,
        "exp": datetime.utcnow() + timedelta(minutes=exp_minutes),
        "iat": datetime.utcnow(),
    }
    token = jwt.encode(
        payload,
        cfg["JWT_SECRET_KEY"],
        algorithm=cfg.get("JWT_ALGORITHM", "HS256"),
    )
    # In PyJWT>=2.0 encode returns a string
    return token


def decode_jwt_token(token: str) -> Optional[dict]:
    """Decode and verify a JWT, returning the payload or None."""
    cfg = current_app.config
    try:
        payload = jwt.decode(
            token,
            cfg["JWT_SECRET_KEY"],
            algorithms=[cfg.get("JWT_ALGORITHM", "HS256")],
        )
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def _get_token_from_header() -> Optional[str]:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header:
        return None
    parts = auth_header.split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    return None


def jwt_required(fn: Callable):
    """
    Decorator to enforce JWT-based authentication.
    Attaches `request.user` with keys: id, role, college_id.
    """

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        token = _get_token_from_header()
        if not token:
            return {"error": "Authorization token missing"}, 401

        payload = decode_jwt_token(token)
        if not payload:
            return {"error": "Invalid or expired token"}, 401

        # Attach user context to request (simple pattern; for more complex
        # systems consider flask.g or Flask-Login like patterns)
        request.user = {
            "id": int(payload.get("sub")),
            "role": payload.get("role"),
            "college_id": payload.get("college_id"),
        }
        return fn(*args, **kwargs)

    return wrapper


def roles_required(allowed_roles: Iterable[str]):
    """
    Decorator factory enforcing role-based access control.
    Usage:
      @jwt_required
      @roles_required(["faculty"])
    """

    def decorator(fn: Callable):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            user = getattr(request, "user", None)
            if not user or user.get("role") not in allowed_roles:
                return {"error": "Forbidden"}, 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator

