import json
import re
from functools import lru_cache
from pathlib import Path

APPS_DIR = Path("apps")


@lru_cache(maxsize=32)
def get_app(app_id: str) -> dict | None:
    if not re.fullmatch(r"[a-z0-9-]{2,40}", app_id):
        return None
    path = APPS_DIR / f"{app_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8-sig"))


def system_prompt(base: str, app: dict | None) -> str:
    """The app's identity, then the shared grounding rules, then the app's own rules."""
    if not app:
        return base
    text = f"{app['identity']}\n\n{base[base.index('Rules:'):]}"
    if app.get("extra_rules"):
        text += "\n\nAdditional rules for this application:\n"
        text += "\n".join(f"- {rule}" for rule in app["extra_rules"])
    return text