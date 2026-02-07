from flask import Blueprint, current_app, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from .db import db
from .models import User
from .security import create_jwt_token, verify_password

auth_bp = Blueprint("auth", __name__)

# Attach a stricter rate limit to auth endpoints to mitigate brute-force attempts.
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
    storage_uri="memory://",
)


@auth_bp.record
def record_params(setup_state):
    """Bind limiter to the Flask app context when blueprint is registered."""
    app = setup_state.app
    limiter.init_app(app)


@auth_bp.post("/login")
@limiter.limit("5 per minute")
def login():
    """
    Login endpoint for both students and faculty.

    Expected JSON:
    {
      "college_id": "STU001",
      "password": "secret"
    }

    Returns JWT and role information on success.
    """
    data = request.get_json(force=True, silent=True) or {}
    college_id = (data.get("college_id") or "").strip()
    password = data.get("password") or ""

    if not college_id or not password:
        return {"error": "college_id and password are required"}, 400

    user = User.query.filter_by(college_id=college_id).first()
    if not user or not verify_password(password, user.password_hash):
        # Do not reveal whether user exists to avoid enumeration
        return {"error": "Invalid credentials"}, 401

    token = create_jwt_token(user.id, user.role, user.college_id)

    return {
        "access_token": token,
        "user": {
            "id": user.id,
            "college_id": user.college_id,
            "name": user.name,
            "role": user.role,
        },
    }, 200

