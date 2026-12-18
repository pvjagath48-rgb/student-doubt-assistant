"""Student Doubt Assistant - Flask web app that sends a student's question to the Gemini API."""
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
