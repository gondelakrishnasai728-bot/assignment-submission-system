import hashlib
import os
import uuid
from typing import Tuple

from flask import current_app
from werkzeug.utils import secure_filename


def allowed_file(filename: str) -> bool:
    """Validate file extension against an allowlist."""
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config.get("ALLOWED_EXTENSIONS", set())


def store_uploaded_file(file_storage) -> Tuple[str, str, str]:
    """
    Securely store an uploaded file on the server.

    Returns:
        stored_filename, original_filename, sha256_hex
    """
    upload_folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_folder, exist_ok=True)

    original_filename = secure_filename(file_storage.filename)
    # Use UUID to avoid collisions and information leakage
    ext = original_filename.rsplit(".", 1)[1].lower()
    stored_filename = f"{uuid.uuid4().hex}.{ext}"
    full_path = os.path.join(upload_folder, stored_filename)

    # Stream file to disk and compute SHA-256 in one pass
    sha256 = hashlib.sha256()
    with open(full_path, "wb") as f:
        for chunk in file_storage.stream:
            if not chunk:
                break
            sha256.update(chunk)
            f.write(chunk)

    file_hash = sha256.hexdigest()
    return stored_filename, original_filename, file_hash


def verify_file_integrity(stored_filename: str, expected_hash: str) -> bool:
    """
    Recompute SHA-256 for the stored file and compare to the expected hash.
    """
    upload_folder = current_app.config["UPLOAD_FOLDER"]
    full_path = os.path.join(upload_folder, stored_filename)
    if not os.path.exists(full_path):
        return False

    sha256 = hashlib.sha256()
    with open(full_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)

    return sha256.hexdigest() == expected_hash


def get_file_path(stored_filename: str) -> str:
    upload_folder = current_app.config["UPLOAD_FOLDER"]
    return os.path.join(upload_folder, stored_filename)

