"""Times how fast each Gemini model answers.
Run from the backend folder (venv active):   python test_gemini.py
"""
import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()
KEY = os.environ.get("GEMINI_API_KEY")
if not KEY:
    raise SystemExit("GEMINI_API_KEY was not found in your .env file.")

URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
MODELS = ["gemini-flash-lite-latest", "gemini-flash-latest", "gemini-3.8-flash"]

# 1) Is Google reachable from this computer at all?
start = time.time()
try:
    requests.get("https://generativelanguage.googleapis.com", timeout=15)
    print(f"Network check: reached Google in {round(time.time() - start, 1)}s")
except Exception as exc:
    print(f"Network check FAILED after {round(time.time() - start, 1)}s: {type(exc).__name__}")
    print("Your connection, VPN or firewall is blocking Google. Try another network.")

# 2) How fast does each model reply to a tiny question?
print()
for model in MODELS:
    start = time.time()
    try:
        r = requests.post(
            URL.format(model),
            headers={"x-goog-api-key": KEY, "Content-Type": "application/json"},
            json={
                "contents": [{"role": "user", "parts": [{"text": "Reply with the single word: ready"}]}],
                "generationConfig": {"maxOutputTokens": 256},
            },
            timeout=60,
        )
        secs = round(time.time() - start, 1)
        if r.ok:
            usage = r.json().get("usageMetadata", {})
            note = f"thinking tokens used: {usage.get('thoughtsTokenCount', 0)}"
        else:
            note = r.text[:150].replace("\n", " ")
        print(f"{model:28} HTTP {r.status_code}  {secs}s  {note}")
    except Exception as exc:
        print(f"{model:28} FAILED after {round(time.time() - start, 1)}s  ({type(exc).__name__})")