import threading
from datetime import datetime

import requests
from flask import Blueprint, current_app, request

from .db import db
from .file_utils import allowed_file, store_uploaded_file
from .models import Assignment, Submission, User
from .security import jwt_required, roles_required
from .text_extraction import extract_text_from_submission

student_bp = Blueprint("student", __name__)


def _run_plagiarism_analysis_async(submission_id: int):
    """
    Background worker to:
    - extract text
    - build corpus (previous submissions + reference docs)
    - call AI service
    - store results in DB and update submission status
    """
    import traceback
    
    with current_app.app_context():
        try:
            submission = Submission.query.get(submission_id)
            if not submission:
                print(f"[PLAGIARISM] Submission {submission_id} not found")
                return

            print(f"[PLAGIARISM] Starting analysis for submission {submission_id}")
            extracted = extract_text_from_submission(submission.stored_filename)
            if not extracted:
                submission.status = "REJECTED_INTEGRITY"
                submission.message_to_student = (
                    "We could not read your file. Please ensure it is a valid PDF or DOCX."
                )
                db.session.commit()
                print(f"[PLAGIARISM] Submission {submission_id}: Text extraction failed")
                return

            # Build simple corpus: all other submissions for the same assignment
            # plus potentially other reference texts (could be extended).
            other_submissions = (
                Submission.query.filter(
                    Submission.assignment_id == submission.assignment_id,
                    Submission.id != submission.id,
                )
                .all()
            )

            corpus = []
            for s in other_submissions:
                text = extract_text_from_submission(s.stored_filename)
                if text:
                    corpus.append({"id": s.id, "text": text})

            print(f"[PLAGIARISM] Submission {submission_id}: Extracted text ({len(extracted)} chars), corpus size: {len(corpus)}")

            payload = {
                "submission_id": submission.id,
                "text": extracted,
                "corpus": corpus,
            }

            ai_url = current_app.config["AI_SERVICE_URL"]
            print(f"[PLAGIARISM] Calling AI service at {ai_url}")
            try:
                resp = requests.post(ai_url, json=payload, timeout=60)
                resp.raise_for_status()
                result = resp.json()
                print(f"[PLAGIARISM] AI service response: {result}")
            except Exception as e:
                # Fail closed: if AI fails, mark as needing manual review rather than auto-accept
                print(f"[PLAGIARISM] AI service error for submission {submission_id}: {e}")
                print(traceback.format_exc())
                submission.status = "PENDING_ANALYSIS"
                submission.message_to_student = (
                    "Your submission was received but plagiarism analysis is pending due to a system issue."
                )
                db.session.commit()
                return

            plagiarism_percentage = result.get("plagiarism_percentage", 0.0)
            risk_level = result.get("risk_level", "Low")

            submission.plagiarism_percentage = plagiarism_percentage
            submission.plagiarism_risk = risk_level
            submission.ai_report_json = str(result)

            if risk_level in ("Medium", "High"):
                submission.status = "PLAGIARISED"
                submission.message_to_student = (
                    f"Your submission was rejected due to {plagiarism_percentage}% "
                    f"similarity (risk: {risk_level}). Please review and resubmit."
                )
            else:
                submission.status = "SUCCESS"
                submission.message_to_student = (
                    f"Plagiarism check completed. Similarity: {plagiarism_percentage}%, risk: {risk_level}."
                )

            db.session.commit()
            print(f"[PLAGIARISM] Submission {submission_id} analysis complete: {plagiarism_percentage}% ({risk_level})")
        except Exception as e:
            print(f"[PLAGIARISM] Unexpected error for submission {submission_id}: {e}")
            print(traceback.format_exc())
            try:
                submission = Submission.query.get(submission_id)
                if submission:
                    submission.status = "PENDING_ANALYSIS"
                    submission.message_to_student = "Analysis error occurred. Please contact support."
                    db.session.commit()
            except:
                pass


@student_bp.get("/assignments")
@jwt_required
@roles_required(["student"])
def list_available_assignments():
    """List assignments students can submit to (created by faculty)."""
    assignments = (
        Assignment.query.filter(Assignment.faculty_id.isnot(None))
        .order_by(Assignment.id.desc())
        .all()
    )
    result = []
    for a in assignments:
        creator = User.query.get(a.faculty_id) if a.faculty_id else None
        result.append(
            {
                "id": a.id,
                "title": a.title,
                "description": a.description,
                "deadline_at": a.deadline_at.isoformat() if a.deadline_at else None,
                "created_by": creator.name if creator else None,
            }
        )
    return {"assignments": result}, 200


@student_bp.post("/assignments/<int:assignment_id>/upload")
@jwt_required
@roles_required(["student"])
def upload_assignment(assignment_id: int):
    """
    Student uploads an assignment file.
    - Enforces file type and size
    - Stores file securely and records SHA-256 hash
    - Starts async plagiarism analysis
    """
    user = request.user

    assignment = Assignment.query.get(assignment_id)
    if not assignment:
        return {"error": "Assignment not found"}, 404
    if not assignment.faculty_id:
        return {"error": "This assignment is not open for submissions"}, 400

    # Check deadline
    if assignment.deadline_at and datetime.utcnow() > assignment.deadline_at:
        return {"error": "Deadline has passed for this assignment"}, 400

    if "file" not in request.files:
        return {"error": "No file part in request"}, 400

    file = request.files["file"]
    if file.filename == "":
        return {"error": "No selected file"}, 400

    if not allowed_file(file.filename):
        return {"error": "Only PDF and DOCX files are allowed"}, 400

    # MAX_CONTENT_LENGTH already enforces overall limit; still we can be explicit
    stored_filename, original_filename, file_hash = store_uploaded_file(file)

    submission = Submission(
        assignment_id=assignment.id,
        student_id=user["id"],
        stored_filename=stored_filename,
        original_filename=original_filename,
        file_hash=file_hash,
        status="PENDING_ANALYSIS",
    )
    db.session.add(submission)
    db.session.commit()

    # Start async plagiarism analysis
    thread = threading.Thread(
        target=_run_plagiarism_analysis_async, args=(submission.id,), daemon=True
    )
    thread.start()

    return {
        "message": "File uploaded successfully. Plagiarism analysis will run shortly.",
        "submission_id": submission.id,
    }, 201


@student_bp.get("/submissions")
@jwt_required
@roles_required(["student"])
def list_my_submissions():
    """Allow a student to view only their own submissions and statuses."""
    user = request.user
    submissions = (
        Submission.query.filter_by(student_id=user["id"])
        .order_by(Submission.uploaded_at.desc())
        .all()
    )
    result = []
    for s in submissions:
        result.append(
            {
                "id": s.id,
                "assignment_id": s.assignment_id,
                "uploaded_at": s.uploaded_at.isoformat(),
                "status": s.status,
                "grade": s.grade,
                "plagiarism_percentage": s.plagiarism_percentage,
                "plagiarism_risk": s.plagiarism_risk,
                "message_to_student": s.message_to_student,
            }
        )
    return {"submissions": result}, 200

