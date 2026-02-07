"""
Simple AI-based plagiarism detection using TF-IDF and cosine similarity.

This module is kept separate from the main web backend to:
- Limit the attack surface of the core application
- Allow scaling the analysis service independently
- Make it easy to swap out the ML model later (e.g., sentence transformers)
"""

from typing import Dict, List

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def _risk_level(score: float) -> str:
    """
    Map similarity score (0-1) to a risk bucket.
    Thresholds can be tuned based on institutional policy.
    """
    if score >= 0.8:
        return "High"
    if score >= 0.5:
        return "Medium"
    return "Low"


def analyze_submission(
    submission_id: int, text: str, corpus: List[Dict[str, str]]
) -> Dict:
    """
    Analyze plagiarism by computing TF-IDF vectors over the submission
    and comparison corpus (previous submissions + reference docs).

    Returns a JSON-serializable dict:
    {
      "submission_id": int,
      "plagiarism_percentage": float,
      "risk_level": "Low" | "Medium" | "High",
      "most_similar_source": { "id": int | None, "similarity": float }
    }
    """
    # Ensure text is non-empty and corpus has at least one item
    cleaned_corpus_texts = [item.get("text", "") for item in corpus if item.get("text")]
    if not text.strip() or not cleaned_corpus_texts:
        return {
            "submission_id": submission_id,
            "plagiarism_percentage": 0.0,
            "risk_level": "Low",
            "most_similar_source": {"id": None, "similarity": 0.0},
        }

    documents = [text] + cleaned_corpus_texts

    # Basic TF-IDF vectorization; in production you may want:
    # - Custom tokenization
    # - Stop-word lists for your language
    # - N-grams, etc.
    vectorizer = TfidfVectorizer(stop_words="english")
    tfidf_matrix = vectorizer.fit_transform(documents)

    # Compute cosine similarity between submission (index 0) and others
    similarities = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()

    if similarities.size == 0:
        max_similarity = 0.0
        most_similar_id = None
    else:
        max_index = int(np.argmax(similarities))
        max_similarity = float(similarities[max_index])
        most_similar_id = corpus[max_index].get("id")

    plagiarism_percentage = max_similarity * 100.0
    risk = _risk_level(max_similarity)

    return {
        "submission_id": submission_id,
        "plagiarism_percentage": round(plagiarism_percentage, 2),
        "risk_level": risk,
        "most_similar_source": {
            "id": most_similar_id,
            "similarity": round(max_similarity, 4),
        },
    }

