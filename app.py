"""Student Doubt Assistant - Flask web app that sends a student's question to the Gemini API."""
import json
import os
import traceback

from flask import Flask, jsonify, render_template, request

try:                                   # optional: load GEMINI_API_KEY from a .env file
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)

MAX_LEN = 1000                                         # maximum question length (Test T2)
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")


@app.route("/")
def home():
    return render_template("studio.html")


@app.route("/workspace")
def workspace():
    return render_template("workspace.html")


@app.route("/quiz")
def quiz():
    return render_template("quiz.html")


@app.route("/generate-quiz", methods=["POST"])
def generate_quiz():
    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or "").strip()
    difficulty = (data.get("difficulty") or "Medium").strip()
    count = int(data.get("count") or 5)
    if not topic:
        return jsonify({"error": "Please enter a subject or topic."}), 400
    if count not in (5, 10, 15):
        return jsonify({"error": "Choose 5, 10, or 15 questions."}), 400
    try:
        from google import genai
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        prompt = ("Create a multiple-choice academic quiz as strict JSON only. "
                  "Return an object with a questions array. Each item must contain "
                  "question (string), options (array of exactly four strings), "
                  "answer (zero-based integer 0-3), and explanation (string). "
                  f"Topic: {topic}. Difficulty: {difficulty}. Number of questions: {count}.")
        response = client.models.generate_content(model=MODEL, contents=prompt)
        raw = (response.text or "").strip().replace("```json", "").replace("```", "").strip()
        payload = json.loads(raw)
        questions = payload.get("questions", [])
        if len(questions) != count or any(
            not isinstance(q.get("question"), str)
            or not isinstance(q.get("options"), list) or len(q["options"]) != 4
            or q.get("answer") not in (0, 1, 2, 3)
            for q in questions
        ):
            raise ValueError("The AI returned an invalid quiz structure.")
        return jsonify({"questions": questions})
    except json.JSONDecodeError:
        return jsonify({"error": "The AI returned an unreadable quiz. Please try again."}), 502
    except Exception:
        traceback.print_exc()
        return jsonify({"error": "The quiz service is not available right now. Please try again."}), 502


@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()

    if not question:                                   # Test T1: empty question
        return jsonify({"error": "Please type a question."}), 400
    if len(question) > MAX_LEN:                        # Test T2: question too long
        return jsonify({"error": "Question is too long. Please keep it under 1000 characters."}), 400

    try:                                               # Tests T3, T4: valid questions
        from google import genai
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        prompt = ("You are a helpful tutor for engineering students. "
                  "Explain clearly in under 150 words.\n\nQuestion: " + question)
        response = client.models.generate_content(model=MODEL, contents=prompt)
        return jsonify({"answer": response.text})
    except Exception:                                  # Test T5: wrong key / no internet
        traceback.print_exc()                          # real error is shown in the terminal
        return jsonify({"error": "The AI service is not available right now. Please try again."}), 502


if __name__ == "__main__":
    app.run(debug=False)
