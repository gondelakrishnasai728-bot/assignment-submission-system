from datetime import datetime

from .db import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # "student" or "faculty"
    password_hash = db.Column(db.LargeBinary(128), nullable=False)

    submissions = db.relationship("Submission", backref="student", lazy=True)


class Assignment(db.Model):
    __tablename__ = "assignments"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    # Last date and time for submissions
    deadline_at = db.Column(db.DateTime, nullable=True)
    # Faculty who created this assignment; submissions go only to this faculty
    faculty_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)

    submissions = db.relationship("Submission", backref="assignment", lazy=True)


class Submission(db.Model):
    __tablename__ = "submissions"

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(
        db.Integer, db.ForeignKey("assignments.id"), nullable=False, index=True
    )
    student_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )

    # File metadata
    stored_filename = db.Column(db.String(200), nullable=False)
    original_filename = db.Column(db.String(200), nullable=False)
    file_hash = db.Column(db.String(64), nullable=False)  # SHA-256 hex
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Status and grading
    status = db.Column(
        db.String(50),
        nullable=False,
        default="PENDING_ANALYSIS",
    )  # PENDING_ANALYSIS, SUBMITTED_OK, REJECTED_PLAGIARISM, REJECTED_INTEGRITY
    grade = db.Column(db.String(10), nullable=True)
    faculty_feedback = db.Column(db.Text, nullable=True)

    # Plagiarism report
    plagiarism_percentage = db.Column(db.Float, nullable=True)
    plagiarism_risk = db.Column(db.String(20), nullable=True)  # Low/Medium/High
    ai_report_json = db.Column(db.Text, nullable=True)

    # Messages/notifications to student
    message_to_student = db.Column(db.Text, nullable=True)

