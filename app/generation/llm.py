import os
import time

from dotenv import load_dotenv

load_dotenv()

PROVIDER = os.getenv("LLM_PROVIDER", "gemini").strip().lower()   # "gemini" or "none"
MODEL = os.getenv("GEMINI_MODEL", "").strip()
MAX_OUTPUT_TOKENS = 1024
TRIES = 3


class LLMUnavailable(Exception):
    """The model can't answer right now: not configured, quota reached, or a network error."""


def llm_enabled() -> bool:
    return PROVIDER != "none" and bool(os.getenv("GEMINI_API_KEY", "").strip()) and bool(MODEL)


_client = None


def _gemini_client():
    global _client
    if _client is None:
        from google import genai
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())
    return _client


def generate(messages: list[dict]) -> str:
    """messages: [{"role": "system" | "user", "content": "..."}]. Returns the reply text."""
    if not llm_enabled():
        raise LLMUnavailable("the AI writer is not configured")

    from google.genai import types

    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    user = "\n\n".join(m["content"] for m in messages if m["role"] == "user")
    config = types.GenerateContentConfig(
        system_instruction=system,
        temperature=0.2,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )

    last_error = None
    for attempt in range(TRIES):
        try:
            resp = _gemini_client().models.generate_content(
                model=MODEL, contents=user, config=config
            )
            text = (resp.text or "").strip()
            if not text:
                raise LLMUnavailable("the model returned an empty answer")
            return text
        except LLMUnavailable:
            raise
        except Exception as e:   # network errors, quota, server errors
            last_error = e
            code = getattr(e, "code", None)
            if code == 429 or "RESOURCE_EXHAUSTED" in str(e):
                raise LLMUnavailable("the free quota or rate limit has been reached")
            time.sleep(2 * (attempt + 1))
    raise LLMUnavailable(f"the model call failed ({type(last_error).__name__})")