import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

key = os.environ.get("GEMINI_API_KEY")
if not key:
    raise SystemExit(
        "GEMINI_API_KEY was not found. Set it in PowerShell or add it to a local .env file."
    )

print("Key found:", bool(key))
client = genai.Client(api_key=key)
response = client.models.generate_content(
    model=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
    contents="Say hello in one line",
)
print(response.text)
