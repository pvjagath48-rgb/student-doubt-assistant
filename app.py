"""VEYRA — an AI learning environment backed by Gemini."""
import json
import os
import traceback
from flask import Flask, jsonify, render_template, request

from fallback import find_answer

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)
app.secret_key = os.environ.get("VEYRA_SECRET_KEY", "veyra-local-learning-studio")
MAX_LEN = 1000
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")


def _api_key():
    """Return a usable API key, treating blank environment values as missing."""
    return (os.environ.get("GEMINI_API_KEY") or "").strip()


def _client():
    from google import genai
    key = _api_key()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")
    return genai.Client(api_key=key)


def _missing_key_error():
    return jsonify({
        "error": "AI is not configured. Add GEMINI_API_KEY to your .env file and restart the app."
    }), 503


@app.route("/")
def home():
    return render_template("studio.html")


@app.route("/workspace")
def workspace():
    return render_template("workspace.html")


@app.route("/quiz")
def quiz():
    return render_template("quiz.html")


@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"error": "Please type a question."}), 400
    if len(question) > MAX_LEN:
        return jsonify({"error": "Question is too long. Please keep it under 1000 characters."}), 400
    if not _api_key():
        local_answer = find_answer(question)
        if local_answer:
            return jsonify({"answer": local_answer, "offline": True})
        return _missing_key_error()
    try:
        response = _client().models.generate_content(
            model=MODEL,
            contents=("You are VEYRA, a careful and encouraging tutor. Explain clearly, use headings when useful, "
                      "and keep the answer concise unless the student asks for depth.\n\n" + question),
        )
        return jsonify({"answer": response.text or "No answer returned."})
    except Exception:
        traceback.print_exc()
        # Keep the app useful during local development and when the API key is
        # temporarily unavailable. The fallback only answers entries explicitly
        # covered by fallback.py; unknown questions still get a clear setup error.
        local_answer = find_answer(question)
        if local_answer:
            return jsonify({"answer": local_answer, "offline": True})
        return jsonify({"error": "The AI service is temporarily unavailable. Please try again."}), 502


@app.route("/generate-quiz", methods=["POST"])
def generate_quiz():
    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or "").strip()
    difficulty = (data.get("difficulty") or "Medium").strip()
    try:
        count = int(data.get("count") or 5)
    except (TypeError, ValueError):
        count = 0
    if not topic:
        return jsonify({"error": "Please enter a subject or topic."}), 400
    if count not in (5, 10, 15, 20):
        return jsonify({"error": "Choose 5, 10, 15, or 20 questions."}), 400
    if not _api_key():
        return _missing_key_error()
    try:
        prompt = ("Create a multiple-choice academic quiz as strict JSON only. Return an object with a questions array. "
                  "Each item must contain question (string), options (array of exactly four strings), "
                  "answer (zero-based integer 0-3), and explanation (string). "
                  f"Topic: {topic}. Difficulty: {difficulty}. Number of questions: {count}.")
        raw = (_client().models.generate_content(model=MODEL, contents=prompt).text or "").strip()
        payload = json.loads(raw.replace("```json", "").replace("```", "").strip())
        questions = payload.get("questions", [])
        valid = len(questions) == count and all(
            isinstance(q.get("question"), str) and isinstance(q.get("options"), list)
            and len(q["options"]) == 4 and q.get("answer") in (0, 1, 2, 3)
            for q in questions
        )
        if not valid:
            raise ValueError("Invalid quiz structure")
        return jsonify({"questions": questions})
    except json.JSONDecodeError:
        return jsonify({"error": "The AI returned an unreadable quiz. Please try again."}), 502
    except Exception:
        traceback.print_exc()
        return jsonify({"error": "The quiz service is not available right now. Please try again."}), 502


if __name__ == "__main__":
    app.run(debug=False)
