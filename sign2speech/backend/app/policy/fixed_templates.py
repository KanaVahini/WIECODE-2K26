import json
from pathlib import Path
from functools import lru_cache


ALLOWLIST_PATH = Path(__file__).with_name(
    "safe_fixed_templates.json"
)


@lru_cache(maxsize=1)
def load_allowlist():
    with ALLOWLIST_PATH.open(encoding="utf-8") as file:
        return json.load(file)


def is_safe_fixed_template(
    scenario,
    slot,
    language,
    text,
    sensitivity="L0"
):
    if sensitivity != "L0":
        return False

    if slot == "secret":
        return False

    if not text or "{" in text or "}" in text:
        return False

    key = f"{scenario}|{slot}|{language}"

    return text in load_allowlist().get(key, [])