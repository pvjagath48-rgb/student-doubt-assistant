"""VEYRA — an AI learning environment backed by Gemini."""
import json
import os
from functools import lru_cache
from pathlib import Path
from flask import Flask, jsonify, render_template, request

from fallback import find_answer

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).with_name(".env"), override=True, encoding="utf-8-sig")
except ImportError:
    pass

app = Flask(__name__)
app.secret_key = os.environ.get("VEYRA_SECRET_KEY", "veyra-local-learning-studio")
MAX_LEN = 1000
# Keep the model configurable, but use the current Flash-Lite model by default.
# Older 2.5 models can return 404 for newer API projects.
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")


def _api_key():
    """Return a usable API key, treating blank and placeholder values as missing."""
    value = (os.environ.get("GEMINI_API_KEY") or os.environ.get("Gemini_API_Key") or "").strip()
    placeholders = {"paste_your_key_here", "your_key", "your_api_key", "your-api-key", "your key", "gemini_api_key", "<your-api-key>"}
    lowered = value.lower()
    if (not value or lowered in placeholders or lowered.startswith(("your_", "your-"))
            or "your api key" in lowered or lowered.startswith("replace_me")
            or (value.startswith("<") and value.endswith(">"))):
        return ""
    return value


@lru_cache(maxsize=1)
def _client():
    """Create one reusable Gemini client per worker process.

    Creating a client for every request can leave the SDK's shared HTTP
    transport closed while the next request is still trying to use it.
    """
    from google import genai
    key = _api_key()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")
    return genai.Client(api_key=key)


def _missing_key_error():
    return jsonify({"error": "The AI service is not available right now. Please try again."}), 502


def _generate(model, contents):
    """Generate content and recover once from a stale SDK transport."""
    try:
        return _client().models.generate_content(model=model, contents=contents)
    except RuntimeError as error:
        if "client has been closed" not in str(error).lower():
            raise
        _client.cache_clear()
        return _client().models.generate_content(model=model, contents=contents)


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
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    question_value = data.get("question")
    question = question_value.strip() if isinstance(question_value, str) else ""
    instruction_value = data.get("instruction")
    instruction = instruction_value.strip() if isinstance(instruction_value, str) else ""
    if not question:
        return jsonify({"error": "Please type a question."}), 400
    if len(question) > MAX_LEN:
        return jsonify({"error": "Question is too long. Please keep it under 1000 characters."}), 400
    if len(instruction) > 500:
        return jsonify({"error": "Instruction is too long. Please keep it under 500 characters."}), 400
    if not _api_key():
        local_answer = find_answer(question)
        if local_answer:
            return jsonify({"answer": local_answer, "offline": True})
        return _missing_key_error()
    try:
        contents = ("You are VEYRA, a careful and encouraging tutor. Explain clearly, use headings when useful, "
                    "and keep the answer concise unless the student asks for depth.\n\n")
        if instruction:
            contents += f"Additional context: {instruction}\n\n"
        contents += question
        response = None
        models = [MODEL]
        if MODEL != "gemini-3.5-flash-lite":
            models.append("gemini-3.5-flash-lite")
        for model in models:
            try:
                response = _generate(model, contents)
                break
            except Exception as error:
                # Some API keys cannot access older models even though the
                # model name is recognized. Try the current model instead.
                if getattr(error, "code", None) != 404:
                    raise
        if response is None:
            raise RuntimeError(f"No supported Gemini model found: {', '.join(models)}")
        return jsonify({"answer": response.text or "No answer returned."})
    except Exception as e:
        app.logger.exception("Gemini request failed")
        local_answer = find_answer(question)
        if local_answer:
            return jsonify({"answer": local_answer, "offline": True})

        code = getattr(e, "code", None)
        reasons = {
            400: "Gemini rejected the request. Check that your API key is correct.",
            401: "The API key is not valid. Create a new key.",
            403: "This API key is not allowed to use Gemini. Create a new key.",
            404: "The model was not found. Check GEMINI_MODEL.",
            429: "Usage limit reached. Wait a while and try again.",
            500: "Gemini had a server error. Try again.",
            503: "Gemini is busy. Try again in a minute.",
        }
        reason = reasons.get(code, "Could not connect. Check your internet and the terminal.")
        return jsonify({"error": f"{reason} ({code or type(e).__name__})"}), 502


@app.route("/generate-quiz", methods=["POST"])
def generate_quiz():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    topic_value = data.get("topic")
    topic = topic_value.strip() if isinstance(topic_value, str) else ""
    difficulty_value = data.get("difficulty")
    difficulty = difficulty_value.strip() if isinstance(difficulty_value, str) and difficulty_value.strip() else "Medium"
    try:
        count = int(data.get("count") or 5)
    except (TypeError, ValueError):
        count = 0
    if not topic:
        return jsonify({"error": "Please enter a subject or topic."}), 400
    if len(topic) > MAX_LEN:
        return jsonify({"error": "Topic is too long. Please keep it under 1000 characters."}), 400
    if count not in (5, 10, 15, 20):
        return jsonify({"error": "Choose 5, 10, 15, or 20 questions."}), 400
    if not _api_key():
        return _missing_key_error()
    try:
        prompt = ("Create a multiple-choice academic quiz as strict JSON only. Return an object with a questions array. "
                  "Each item must contain question (string), options (array of exactly four strings), "
                  "answer (zero-based integer 0-3), and explanation (string). "
                  f"Topic: {topic}. Difficulty: {difficulty}. Number of questions: {count}.")
        from google.genai import types
        raw = (_client().models.generate_content(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        ).text or "").strip()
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
        return jsonify({"error": "The quiz service is not available right now. Please try again."}), 502


if __name__ == "__main__":
    app.run(debug=False)
