import json
from datetime import datetime

from flask import Blueprint, Response, current_app, request, send_file

from .db import db
from .file_utils import get_file_path, verify_file_integrity
from .models import Assignment, Submission, User
from .security import jwt_required, roles_required

faculty_bp = Blueprint("faculty", __name__)


@faculty_bp.post("/assignments")
@jwt_required
@roles_required(["faculty"])
def create_assignment():
    """
    Create a new assignment with optional deadline.
    Expected JSON:
    {
      "title": "...",
      "description": "...",
      "deadline_at": "2026-02-10T23:59:00Z"  # optional ISO 8601
    }
    """
    data = request.get_json(force=True, silent=True) or {}
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    deadline_str = data.get("deadline_at")

    if not title:
        return {"error": "title is required"}, 400

    deadline_at = None
    if deadline_str:
        try:
            # Parse simple ISO 8601-like format
            deadline_at = datetime.fromisoformat(deadline_str.replace("Z", "+00:00"))
        except ValueError:
            return {"error": "Invalid deadline_at format"}, 400

    faculty_id = request.user["id"]
    assignment = Assignment(
        title=title,
        description=description,
        deadline_at=deadline_at,
        faculty_id=faculty_id,
    )
    db.session.add(assignment)
    db.session.commit()

    return {
        "id": assignment.id,
        "title": assignment.title,
        "description": assignment.description,
        "deadline_at": assignment.deadline_at.isoformat() if assignment.deadline_at else None,
    }, 201


@faculty_bp.patch("/assignments/<int:assignment_id>/deadline")
@jwt_required
@roles_required(["faculty"])
def update_deadline(assignment_id: int):
    """Update last date and time for the assignment."""
    assignment = Assignment.query.get(assignment_id)
    if not assignment:
        return {"error": "Assignment not found"}, 404
    if assignment.faculty_id != request.user["id"]:
        return {"error": "You can only update assignments you created"}, 403

    data = request.get_json(force=True, silent=True) or {}
    deadline_str = data.get("deadline_at")
    if not deadline_str:
        return {"error": "deadline_at is required"}, 400

    try:
        assignment.deadline_at = datetime.fromisoformat(deadline_str.replace("Z", "+00:00"))
    except ValueError:
        return {"error": "Invalid deadline_at format"}, 400

    db.session.commit()
    return {"message": "Deadline updated"}, 200


@faculty_bp.get("/submissions")
@jwt_required
@roles_required(["faculty"])
def list_all_submissions():
    """Faculty can view submissions only for assignments they created."""
    faculty_id = request.user["id"]
    submissions = (
        Submission.query.join(Assignment)
        .filter(Assignment.faculty_id == faculty_id)
        .order_by(Submission.uploaded_at.desc())
        .all()
    )
    result = []
    for s in submissions:
        student = User.query.get(s.student_id)
        result.append(
            {
                "id": s.id,
                "assignment_id": s.assignment_id,
                "student_id": s.student_id,
                "student_college_id": student.college_id if student else None,
                "student_name": student.name if student else None,
                "uploaded_at": s.uploaded_at.isoformat(),
                "status": s.status,
                "grade": s.grade,
                "plagiarism_percentage": s.plagiarism_percentage,
                "plagiarism_risk": s.plagiarism_risk,
                "plagiarism_match": _parse_plagiarism_match(s.ai_report_json),
                "message_to_student": s.message_to_student,
            }
        )
    return {"submissions": result}, 200


def _parse_plagiarism_match(ai_report_json):
    if not ai_report_json:
        return None
    try:
        report = json.loads(ai_report_json)
        return report.get("most_similar_source")
    except (json.JSONDecodeError, TypeError):
        return None


@faculty_bp.get("/submissions/<int:submission_id>/download")
@jwt_required
@roles_required(["faculty"])
def download_submission(submission_id: int):
    """
    Allow faculty to download a submission after verifying integrity.
    If the SHA-256 hash does not match, reject and notify the student.
    """
    submission = Submission.query.get(submission_id)
    if not submission:
        return {"error": "Submission not found"}, 404
    assignment = Assignment.query.get(submission.assignment_id)
    if not assignment or assignment.faculty_id != request.user["id"]:
        return {"error": "You can only download submissions for assignments you created"}, 403

    integrity_ok = verify_file_integrity(
        submission.stored_filename, submission.file_hash
    )
    if not integrity_ok:
        submission.status = "REJECTED_INTEGRITY"
        submission.message_to_student = (
            "Your submitted file appears to be corrupted or has been altered. "
            "Please resubmit a valid file."
        )
        db.session.commit()
        return {
            "error": "File integrity check failed; download rejected and student notified."
        }, 409

    path = get_file_path(submission.stored_filename)
    # Use send_file without exposing internal path structure
    return send_file(
        path,
        as_attachment=True,
        download_name=submission.original_filename,
    )


@faculty_bp.post("/submissions/<int:submission_id>/grade")
@jwt_required
@roles_required(["faculty"])
def grade_submission(submission_id: int):
    """
    Assign a grade and optional feedback to a submission.
    Expected JSON:
    {
      "grade": "A",
      "feedback": "Well done"
    }
    """
    submission = Submission.query.get(submission_id)
    if not submission:
        return {"error": "Submission not found"}, 404
    assignment = Assignment.query.get(submission.assignment_id)
    if not assignment or assignment.faculty_id != request.user["id"]:
        return {"error": "You can only grade submissions for assignments you created"}, 403

    data = request.get_json(force=True, silent=True) or {}
    grade = (data.get("grade") or "").strip()
    feedback = (data.get("feedback") or "").strip()

    if not grade:
        return {"error": "grade is required"}, 400

    submission.grade = grade
    submission.faculty_feedback = feedback
    submission.status = "DONE"
    submission.message_to_student = (
        f"Your assignment has been graded. Grade: {grade}. Feedback: {feedback}"
        if feedback
        else f"Your assignment has been graded. Grade: {grade}."
    )

    db.session.commit()
    return {"message": "Grade saved"}, 200


@faculty_bp.get("/assignments")
@jwt_required
@roles_required(["faculty"])
def list_assignments():
    """List assignments created by this faculty."""
    faculty_id = request.user["id"]
    assignments = Assignment.query.filter(Assignment.faculty_id == faculty_id).order_by(Assignment.id.desc()).all()
    result = []
    for a in assignments:
        result.append(
            {
                "id": a.id,
                "title": a.title,
                "description": a.description,
                "deadline_at": a.deadline_at.isoformat() if a.deadline_at else None,
            }
        )
    return {"assignments": result}, 200

