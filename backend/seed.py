"""
Simple seeding script to create mock student and faculty accounts
and an example assignment.

Run:
    python -m backend.seed
"""

from datetime import datetime, timedelta

from .app import create_app
from .db import db
from .models import Assignment, User
from .security import hash_password


def seed():
    app = create_app()
    with app.app_context():
        db.create_all()
        # Add faculty_id to assignments if missing (migration for existing DBs)
        try:
            from sqlalchemy import text
            with db.engine.connect() as conn:
                conn.execute(text("ALTER TABLE assignments ADD COLUMN faculty_id INT NULL"))
                conn.commit()
        except Exception:
            pass  # Column may already exist

        # Students: STU001 -> password student001, STU002 -> student002, etc.
        students = [
            ("STU001", "Alice Student"),
            ("STU002", "Bob Johnson"),
            ("STU003", "Carol Williams"),
            ("STU004", "David Brown"),
            ("STU005", "Eva Martinez"),
            ("STU006", "Frank Chen"),
            ("STU007", "Grace Lee"),
        ]
        for college_id, name in students:
            password = "student" + college_id[3:]
            user = User.query.filter_by(college_id=college_id).first()
            if not user:
                db.session.add(User(
                    college_id=college_id,
                    name=name,
                    role="student",
                    password_hash=hash_password(password),
                ))
            else:
                user.password_hash = hash_password(password)

        # Faculty: FAC001 -> password faculty001, FAC002 -> faculty002, etc.
        faculty_list = [
            ("FAC001", "Dr. Bob Faculty"),
            ("FAC002", "Dr. Sarah Miller"),
            ("FAC003", "Prof. James Wilson"),
        ]
        for college_id, name in faculty_list:
            password = "faculty" + college_id[3:]
            user = User.query.filter_by(college_id=college_id).first()
            if not user:
                db.session.add(User(
                    college_id=college_id,
                    name=name,
                    role="faculty",
                    password_hash=hash_password(password),
                ))
            else:
                user.password_hash = hash_password(password)

        db.session.flush()
        fac001 = User.query.filter_by(college_id="FAC001").first()

        if not Assignment.query.first() and fac001:
            assignment = Assignment(
                title="Sample Assignment 1",
                description="Write a short report about cybersecurity best practices.",
                deadline_at=datetime.utcnow() + timedelta(days=7),
                faculty_id=fac001.id,
            )
            db.session.add(assignment)

        for a in Assignment.query.filter(Assignment.faculty_id.is_(None)).all():
            if fac001:
                a.faculty_id = fac001.id

        db.session.commit()
        print("Seed data inserted.")
        print("\n--- Students (password: student001, student002, ...) ---")
        for college_id, name in students:
            print(f"  {college_id}  {name}  -> password: student{college_id[3:]}")
        print("\n--- Faculty (password: faculty001, faculty002, ...) ---")
        for college_id, name in faculty_list:
            print(f"  {college_id}  {name}  -> password: faculty{college_id[3:]}")


if __name__ == "__main__":
    seed()

