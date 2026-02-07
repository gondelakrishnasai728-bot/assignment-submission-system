import os
from datetime import timedelta


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-this-in-production")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change-this-jwt-secret")
    JWT_ALGORITHM = "HS256"
    JWT_EXPIRATION_MINUTES = int(os.getenv("JWT_EXPIRATION_MINUTES", "60"))

    # MySQL connection string: mysql+mysqlconnector://user:password@host/dbname
    # Default uses assignuser (create in MySQL: CREATE USER 'assignuser'@'localhost' IDENTIFIED BY 'Assign1234'; GRANT ALL ON assignment_db.* TO 'assignuser'@'localhost';)
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "mysql+mysqlconnector://assignuser:Assign1234@127.0.0.1:3306/assignment_db",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # File upload settings
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "secure_uploads")
    MAX_CONTENT_LENGTH = 1024 * 1024 * 1024  # 1GB
    ALLOWED_EXTENSIONS = {"pdf", "docx"}

    # AI service endpoint
    AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://127.0.0.1:6000/analyze")

