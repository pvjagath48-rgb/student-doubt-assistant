"""Student Doubt Assistant - Flask backend that sends the student's question
to a Large Language Model through an API and returns the generated answer."""
import os
import traceback
from flask import Flask, request, jsonify, render_template
from google import genai
from google.genai import types
from fallback import find_answer

MAX_QUESTION_CHARS = 1000
MODEL = os.environ.get("LLM_MODEL", "gemini-flash-latest")

SYSTEM_PROMPT = (
    "You are a friendly study assistant for engineering students. "
    "Explain concepts step by step in simple language, give a short example "
    "when useful, and keep answers clear and well organised. "
    "If you are not sure about something, say so instead of guessing."
)

app = Flask(__name__)
client = None  # created on first use so the app can start without a key


def get_client():
    global client
    if client is None:
        client = genai.Client()  # reads GEMINI_API_KEY from the environment
    return client


def build_prompt(question: str) -> str:
    """Prompt handler: cleans the question and wraps it for the model."""
    return "Student's question:\n" + question.strip()


def ask_llm(question: str) -> str:
    """LLM API client: sends the prompt and returns the answer text."""
    response = get_client().models.generate_content(
        model=MODEL,
        contents=build_prompt(question),
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            max_output_tokens=800,
        ),
    )
    return response.text or ""


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify(error="Please type a question."), 400
    if len(question) > MAX_QUESTION_CHARS:
        return jsonify(error="Question is too long (max %d characters)." % MAX_QUESTION_CHARS), 400
    try:
        return jsonify(answer=ask_llm(question))
    except Exception:
        traceback.print_exc()
        local = find_answer(question)
        if local:
            return jsonify({"answer": local}), 200
        return jsonify(error="The AI service is not available right now. Please try again."), 502


if __name__ == "__main__":
    app.run(debug=True)
