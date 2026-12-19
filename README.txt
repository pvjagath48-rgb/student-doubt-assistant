Student Doubt Assistant (free Gemini API)
1. Get a free API key: https://aistudio.google.com/apikey (sign in with a Google account)
2. Install dependencies:  python -m pip install -r requirements.txt
3. In PowerShell, set your key (replace the example with your real key):
   $env:GEMINI_API_KEY = "your_key"
4. python app.py
5. Open http://127.0.0.1:5000
The default model is gemini-3.5-flash-lite. To override it, set a supported model name:
   $env:GEMINI_MODEL = "gemini-3.5-flash-lite"

VEYRA includes a cinematic learning command centre, Gemini-backed question answering, quiz generation and evaluation, study-material generation, flashcards, study planning, and browser-local learning insights. No account is required; local activity stays in the current browser.

Optional .env file support: install python-dotenv with
   python -m pip install python-dotenv
Then add GEMINI_API_KEY=your_key to a local .env file. Keep the file private and do not commit it.

Run with Docker (optional):
   docker build -t doubt-assistant .
   docker run -p 5000:5000 -e GEMINI_API_KEY=your_key doubt-assistant
Git (optional):
   git init
   git add .
   git commit -m "Student Doubt Assistant"

Test results (16 December 2026, local Flask test client):
- The home page returned HTTP 200 in 5.85 ms.
- An empty question returned HTTP 400 with "Please type a question." in 0.75 ms.
- A whitespace-only question returned HTTP 400 with the same message in 0.23 ms.
- A 1001-character question returned HTTP 400 with the length-limit message in 0.20 ms.
- A valid question without GEMINI_API_KEY returned HTTP 502 with "The AI service is not available right now. Please try again." in 349.15 ms.
- The provided test_gemini.py test did not run because GEMINI_API_KEY was not configured.
- No successful AI-generated answer was observed, so answer quality could not be evaluated.
