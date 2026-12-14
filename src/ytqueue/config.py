"""Loads ytqueue.json and fills in defaults. Every path in it is relative to the file itself."""
import json
from pathlib import Path

DEFAULT_RULES = {
    "title_min": 20,
    "title_mobile_max": 70,
    "hashtags_min": 3,
    "hashtags_max": 5,
    "max_title_emojis": 2,
    "max_title_hashtags": 2,
    "max_title_similarity": 0.8,
    "required_phrases": [],
    "localizations": [],
}
DEFAULTS = {
    "timezone": "+00:00",
    "start_after_hours": 3,
    "language": "en",
    "made_for_kids": False,
    "synthetic_media": False,
    "credentials_dir": "credentials",
    "queue_dir": "queue",
    "sent_dir": "sent",
}


class ConfigError(ValueError):
    pass


def load(path: Path) -> dict:
    if not path.exists():
        raise ConfigError(f"{path} not found. Run `ytqueue init` to create one.")
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise ConfigError(f"{path} is not valid JSON: {e}") from e
    kinds = raw.get("kinds")
    if not kinds:
        raise ConfigError("config needs at least one entry in \"kinds\"")
    for name, k in kinds.items():
        if not k.get("slots") or "category_id" not in k:
            raise ConfigError(f"kind {name!r} needs \"category_id\" and a non-empty \"slots\" list")
    root = path.resolve().parent
    cfg = {**DEFAULTS, **raw, "rules": {**DEFAULT_RULES, **raw.get("rules", {})}}
    return {**cfg, **{k: root / cfg[k] for k in ("credentials_dir", "queue_dir", "sent_dir")}}
