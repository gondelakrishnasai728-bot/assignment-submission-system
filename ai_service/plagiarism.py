"""
Content-based plagiarism detection using TF-IDF and cosine similarity.

Compares the uploaded document TEXT against other uploaded documents' text,
not submission IDs. Also supports exact duplicate detection via content hash.
"""

import re
from typing import Dict, List, Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def _risk_level(score: float) -> str:
    if score >= 0.8:
        return "High"
    if score >= 0.5:
        return "Medium"
    return "Low"


def _normalize_text(text: str) -> str:
    """Normalize text for fairer content comparison."""
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _content_excerpt(text: str, max_len: int = 120) -> str:
    snippet = _normalize_text(text)[:max_len]
    return snippet + ("..." if len(text) > max_len else "")


def analyze_submission(
    submission_id: int,
    text: str,
    corpus: List[Dict[str, str]],
    *,
    current_file_hash: Optional[str] = None,
) -> Dict:
    """
    Compare submission text to other documents' extracted content.

    Each corpus item should include:
      - text: extracted document content (required for similarity)
      - label: human-readable source (e.g. original filename)
      - file_hash: optional SHA-256 of that file (exact duplicate check)

    Returns content-based match info (not dependent on database IDs).
    """
    normalized_submission = _normalize_text(text)

    # Exact duplicate: same file bytes (hash) as another upload
    if current_file_hash:
        for item in corpus:
            other_hash = item.get("file_hash")
            if other_hash and other_hash == current_file_hash:
                label = item.get("label") or "another uploaded file"
                return {
                    "submission_id": submission_id,
                    "plagiarism_percentage": 100.0,
                    "risk_level": "High",
                    "match_type": "exact_duplicate_content",
                    "most_similar_source": {
                        "label": label,
                        "similarity": 1.0,
                        "reason": "Identical file content (same SHA-256 hash) as another submission.",
                    },
                }

    cleaned_corpus = []
    for item in corpus:
        doc_text = item.get("text", "")
        if doc_text and doc_text.strip():
            cleaned_corpus.append(item)

    if not normalized_submission:
        return {
            "submission_id": submission_id,
            "plagiarism_percentage": 0.0,
            "risk_level": "Low",
            "match_type": "no_text",
            "most_similar_source": None,
        }

    if not cleaned_corpus:
        return {
            "submission_id": submission_id,
            "plagiarism_percentage": 0.0,
            "risk_level": "Low",
            "match_type": "no_other_content",
            "most_similar_source": None,
        }

    documents = [normalized_submission] + [
        _normalize_text(item["text"]) for item in cleaned_corpus
    ]

    vectorizer = TfidfVectorizer(stop_words="english")
    tfidf_matrix = vectorizer.fit_transform(documents)
    similarities = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()

    if similarities.size == 0:
        max_similarity = 0.0
        best_match = None
    else:
        max_index = int(np.argmax(similarities))
        max_similarity = float(similarities[max_index])
        best_item = cleaned_corpus[max_index]
        best_match = {
            "label": best_item.get("label") or "another uploaded document",
            "similarity": round(max_similarity, 4),
            "content_preview": _content_excerpt(best_item.get("text", "")),
            "reason": "Text content similarity with another uploaded document.",
        }

    plagiarism_percentage = max_similarity * 100.0
    risk = _risk_level(max_similarity)

    return {
        "submission_id": submission_id,
        "plagiarism_percentage": round(plagiarism_percentage, 2),
        "risk_level": risk,
        "match_type": "text_similarity",
        "most_similar_source": best_match,
    }
