"""Student Doubt Assistant - Flask web app that sends a student's question to the Gemini API."""
import json
import os
import traceback
import re
import uuid
from io import BytesIO
from collections import Counter

from flask import Flask, jsonify, render_template, request, session

try:                                   # optional: load GEMINI_API_KEY from a .env file
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)
app.secret_key = os.environ.get("VEYRA_SECRET_KEY", "veyra-local-learning-studio")
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

MAX_LEN = 1000                                         # maximum question length (Test T2)
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
PDF_SESSIONS = {}
MAX_PDF_MB = 20


def _pdf_session():
    sid = session.get("veyra_pdf_session")
    if not sid:
        sid = uuid.uuid4().hex
        session["veyra_pdf_session"] = sid
    return PDF_SESSIONS.setdefault(sid, {"documents": {}, "active": []})


def _words(value):
    return set(re.findall(r"[a-zA-Z0-9]{3,}", (value or "").lower()))


def _document_overview(pages):
    text = " ".join(p["text"] for p in pages)
    headings = []
    for page in pages:
        for line in page["text"].splitlines():
            line = line.strip()
            if 3 < len(line) < 100 and (line.isupper() or re.match(r"^(chapter|unit|section|[0-9]+[.)])\b", line, re.I)):
                headings.append({"title": line, "page": page["number"]})
    common = Counter(w for w in re.findall(r"[a-zA-Z]{5,}", text.lower()) if w not in {
        "which", "there", "their", "about", "these", "those", "using", "between", "student", "chapter"
    })
    concepts = [w for w, _ in common.most_common(12)]
    first = re.sub(r"\s+", " ", text).strip()
    return {"pages": len(pages), "headings": headings[:30], "concepts": concepts,
            "summary": (first[:480] + ("…" if len(first) > 480 else "")),
            "objectives": [f"Understand {x}" for x in concepts[:4]]}


def _retrieve(docs, query, limit=6):
    wanted = _words(query)
    hits = []
    for doc in docs:
        for page in doc["pages"]:
            words = _words(page["text"])
            score = len(wanted & words)
            if score or not wanted:
                hits.append((score, doc["name"], page["number"], page["text"][:3500]))
    hits.sort(key=lambda x: x[0], reverse=True)
    return hits[:limit]


def _ai(prompt):
    from google import genai
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")
    return genai.Client(api_key=key).models.generate_content(model=MODEL, contents=prompt).text


@app.route("/")
def home():
    return render_template("studio.html")


@app.errorhandler(413)
def too_large(_error):
    return jsonify({"error": f"That file is too large. PDFs must be under {MAX_PDF_MB} MB."}), 413


@app.route("/pdf/upload", methods=["POST"])
def pdf_upload():
    file = request.files.get("file")
    if not file or not file.filename:
        return jsonify({"error": "Choose a PDF to upload."}), 400
    if not file.filename.lower().endswith(".pdf") or file.mimetype not in ("application/pdf", "application/octet-stream", ""):
        return jsonify({"error": "Only PDF files are supported."}), 400
    raw = file.read()
    if not raw or len(raw) > MAX_PDF_MB * 1024 * 1024:
        return jsonify({"error": f"PDFs must be non-empty and under {MAX_PDF_MB} MB."}), 400
    try:
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(raw))
        if reader.is_encrypted:
            try:
                if reader.decrypt("") == 0:
                    return jsonify({"error": "This PDF is password-protected. Unlock it and try again."}), 400
            except Exception:
                return jsonify({"error": "This PDF is password-protected and cannot be read."}), 400
        pages = []
        for i, page in enumerate(reader.pages):
            text = (page.extract_text() or "").strip()
            pages.append({"number": i + 1, "text": text})
        if not pages or not any(p["text"] for p in pages):
            return jsonify({"error": "No selectable text was found. This scanned PDF needs OCR before it can be analysed."}), 422
    except Exception:
        return jsonify({"error": "The PDF is corrupted or could not be opened."}), 400
    doc_id = uuid.uuid4().hex[:10]
    doc = {"id": doc_id, "name": file.filename, "size": len(raw), "pages": pages}
    doc["overview"] = _document_overview(pages)
    store = _pdf_session()
    store["documents"][doc_id] = doc
    if doc_id not in store["active"]:
        store["active"].append(doc_id)
    return jsonify({"document": {k: doc[k] for k in ("id", "name", "size", "overview")}, "active": store["active"]})


@app.route("/pdf/documents", methods=["GET"])
def pdf_documents():
    store = _pdf_session()
    return jsonify({"documents": [{k: d[k] for k in ("id", "name", "size", "overview")} for d in store["documents"].values()], "active": store["active"]})


@app.route("/pdf/<doc_id>", methods=["DELETE"])
def pdf_delete(doc_id):
    store = _pdf_session()
    store["documents"].pop(doc_id, None)
    store["active"] = [x for x in store["active"] if x != doc_id]
    return jsonify({"ok": True})


@app.route("/pdf/page/<doc_id>/<int:page_number>", methods=["GET"])
def pdf_page(doc_id, page_number):
    doc = _pdf_session()["documents"].get(doc_id)
    if not doc or page_number < 1 or page_number > len(doc["pages"]):
        return jsonify({"error": "Page not found."}), 404
    return jsonify({"page": page_number, "text": doc["pages"][page_number - 1]["text"]})


@app.route("/pdf/active", methods=["POST"])
def pdf_active():
    ids = (request.get_json(silent=True) or {}).get("ids", [])
    store = _pdf_session()
    store["active"] = [x for x in ids if x in store["documents"]]
    return jsonify({"active": store["active"]})


@app.route("/pdf/ask", methods=["POST"])
def pdf_ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"error": "Ask a question about the document."}), 400
    store = _pdf_session()
    docs = [store["documents"][x] for x in store["active"] if x in store["documents"]]
    if not docs:
        return jsonify({"error": "Upload and activate a PDF first."}), 400
    hits = _retrieve(docs, question)
    context = "\n\n".join(f"[{name}, page {page}]\n{text}" for _, name, page, text in hits)
    prompt = ("You are VEYRA, a careful PDF-grounded tutor. Answer using the supplied excerpts as the primary source. "
              "Never invent a fact from the document. If it is absent, say so clearly. Distinguish general explanation. "
              "Cite sources inline as [Document, p. N]. Be student-friendly and concise.\n\nQUESTION: " + question + "\n\nEXCERPTS:\n" + context)
    try:
        answer = _ai(prompt)
        citations = [{"document": h[1], "page": h[2]} for h in hits]
        return jsonify({"answer": answer, "citations": citations})
    except Exception:
        traceback.print_exc()
        return jsonify({"error": "The document context is ready, but the AI service is unavailable. Configure GEMINI_API_KEY and try again."}), 502


@app.route("/pdf/action", methods=["POST"])
def pdf_action():
    data = request.get_json(silent=True) or {}
    action, query = data.get("action", "summary"), (data.get("query") or "the document")
    store = _pdf_session()
    docs = [store["documents"][x] for x in store["active"] if x in store["documents"]]
    hits = _retrieve(docs, query, 12)
    context = "\n\n".join(f"[{name}, page {page}]\n{text}" for _, name, page, text in hits)
    instruction = {"summary": "Create a structured summary with headings and page citations.", "quiz": "Create 5 four-option MCQs strictly from the excerpts. Include answer, explanation, and page citation.", "flashcards": "Create 8 concise flashcards with front, back, topic, and page citation.", "exam": "Create an exam-focused revision checklist, key definitions, formulas, and possible questions with page citations.", "page": "Explain the selected page or topic simply, then in detail, including formulas, tables, and diagrams described by the text."}.get(action, "Create useful study notes with page citations.")
    try:
        return jsonify({"answer": _ai(f"You are VEYRA, a grounded study assistant. {instruction} Do not add unsupported facts.\n\n{context}")})
    except Exception:
        traceback.print_exc()
        return jsonify({"error": "The AI service is unavailable. Configure GEMINI_API_KEY and try again."}), 502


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
    if count not in (5, 10, 15, 20):
        return jsonify({"error": "Choose 5, 10, 15, or 20 questions."}), 400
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
