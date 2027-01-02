import json
import time
from pathlib import Path

from app.assist.triage import triage

cases = json.loads(Path("tests/triage_cases.json").read_text(encoding="utf-8-sig"))
category_ok = priority_ok = missed = by_ai = 0

for i, case in enumerate(cases):
    if i:
        time.sleep(6)   # stay within the free rate limit
    r = triage(case["text"])
    c = r["category"] == case["category"]
    p = r["priority"] == case["priority"]
    category_ok += c
    priority_ok += p
    by_ai += r["source"] == "ai"
    missed += case["priority"] == "urgent" and r["priority"] == "normal"
    if not (c and p):
        print(f"CHECK  {case['text']}\n       got {r['category']}/{r['priority']} ({r['source']})")

n = len(cases)
print(f"\nCategory correct: {category_ok}/{n}")
print(f"Priority correct: {priority_ok}/{n}")
print(f"Urgent reports missed: {missed}")
print(f"Answered by AI: {by_ai}/{n}")