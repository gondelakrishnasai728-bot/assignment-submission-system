import os

from flask import Flask, send_from_directory
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from .config import Config
from .db import db, init_db
from .auth import auth_bp
from .student_routes import student_bp
from .faculty_routes import faculty_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # CORS for development; in production, restrict origins
    CORS(app, supports_credentials=True)

    # Rate limiting (especially for auth endpoints)
    limiter = Limiter(
        get_remote_address,
        app=app,
        default_limits=["200 per day", "50 per hour"],
        storage_uri="memory://",
    )

    # Initialize DB
    init_db(app)
    # Create tables on startup if they don't exist yet.
    # In production, prefer migrations (e.g. Alembic).
    with app.app_context():
        db.create_all()

    # Blueprints
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(student_bp, url_prefix="/api/student")
    app.register_blueprint(faculty_bp, url_prefix="/api/faculty")

    @app.get("/api/health")
    def health():
        return {"status": "ok"}, 200

    # Serve frontend for web deployment (single app)
    FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")

    @app.get("/")
    def index():
        return send_from_directory(FRONTEND_DIR, "login.html")

    @app.get("/login.html")
    def login_page():
        return send_from_directory(FRONTEND_DIR, "login.html")

    @app.get("/student.html")
    def student_page():
        return send_from_directory(FRONTEND_DIR, "student.html")

    @app.get("/faculty.html")
    def faculty_page():
        return send_from_directory(FRONTEND_DIR, "faculty.html")

    @app.get("/styles.css")
    def styles():
        return send_from_directory(FRONTEND_DIR, "styles.css")

    return app


if __name__ == "__main__":
    app = create_app()
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)

