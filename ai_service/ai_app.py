import os

from flask import Flask, jsonify, request
from flask_cors import CORS

# Import from the same package (ai_service) when run as a module
from .plagiarism import analyze_submission


def create_ai_app():
    app = Flask(__name__)
    CORS(app)  # Allow backend to call this service

    @app.post("/analyze")
    def analyze():
        """
        Expected JSON body:
        {
          "submission_id": int,
          "text": "extracted text of submission",
          "corpus": [
             {"id": int, "text": "previous submission or reference text"},
             ...
          ]
        }
        """
        try:
            data = request.get_json(force=True, silent=True) or {}
            submission_id = data.get("submission_id")
            text = data.get("text", "")
            corpus = data.get("corpus", [])

            if not isinstance(corpus, list):
                return jsonify({"error": "corpus must be a list"}), 400

            # Allow empty text - plagiarism.py will handle it gracefully
            if not text:
                text = ""

            print(f"[AI_SERVICE] Analyzing submission {submission_id}, text length: {len(text)}, corpus size: {len(corpus)}")
            result = analyze_submission(submission_id, text, corpus)
            print(f"[AI_SERVICE] Result: {result}")
            return jsonify(result), 200
        except Exception as e:
            import traceback
            print(f"[AI_SERVICE] Error: {e}")
            print(traceback.format_exc())
            return jsonify({"error": str(e)}), 500

    @app.get("/health")
    def health():
        return {"status": "ok"}, 200

    return app


if __name__ == "__main__":
    app = create_ai_app()
    port = int(os.getenv("PORT") or os.getenv("AI_PORT", 6000))
    app.run(host="0.0.0.0", port=port, debug=os.getenv("FLASK_DEBUG", "0") == "1")

