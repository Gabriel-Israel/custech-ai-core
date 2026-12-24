import os

from dotenv import load_dotenv
from google import genai

load_dotenv()
key = os.getenv("GEMINI_API_KEY", "").strip()
model = os.getenv("GEMINI_MODEL", "").strip()

if not key:
    raise SystemExit("GEMINI_API_KEY is missing from .env")

client = genai.Client(api_key=key)

try:
    if not model:
        print("No GEMINI_MODEL set. Models your key can use for text generation:\n")
        for m in client.models.list():
            actions = getattr(m, "supported_actions", None)
            if actions is None or "generateContent" in actions:
                print("  ", m.name)
        print("\nPick a small, fast model, put its name in .env as GEMINI_MODEL=...")
        print("(without the 'models/' prefix), then run this script again.")
    else:
        resp = client.models.generate_content(
            model=model, contents="Reply with the single word: ready"
        )
        print("Model replied:", resp.text)
except Exception as e:
    print("Call failed:", type(e).__name__)
    print(str(e)[:600])