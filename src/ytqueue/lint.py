"""Checks a video's metadata against YouTube's hard limits and the channel's own rules."""
import difflib
import re
from collections.abc import Iterable

EMOJI = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
HASHTAG = re.compile(r"#\w+")


def tags_length(tags: list[str]) -> int:
    """Length YouTube counts against the 500-char limit: tags with spaces are quoted, tags are comma-joined."""
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(len(tags) - 1, 0)


def check(meta: dict, rules: dict, kind: dict, others: Iterable[tuple[str, str]] = ()) -> list[str]:
    """Return a list of problems (empty = ready). `others` is (name, title) pairs to catch near-duplicate titles."""
    e, t, d = [], meta.get("title", ""), meta.get("description", "")
    if not rules["title_min"] <= len(t) <= 100:
        e.append(f"title has {len(t)} chars (allowed {rules['title_min']}-100)")
    elif len(t) > rules["title_mobile_max"]:
        e.append(f"title has {len(t)} chars: gets cut on mobile (max {rules['title_mobile_max']})")
    if t.isupper():
        e.append("all-caps title looks like spam")
    if len(d) > 5000:
        e.append("description is over 5000 chars")
    if re.search(r"[<>]", t + d):
        e.append("YouTube rejects < or > in title/description")
    for phrase in rules["required_phrases"] + kind.get("required_phrases", []):
        if phrase.lower() not in d.lower():
            e.append(f"description is missing the required phrase: {phrase!r}")
    tags = [x.lower() for x in HASHTAG.findall(d)]
    if not rules["hashtags_min"] <= len(tags) <= rules["hashtags_max"]:
        e.append(f"{len(tags)} hashtags in description (use {rules['hashtags_min']}-{rules['hashtags_max']})")
    if kind.get("shorts") and "#shorts" not in tags:
        e.append("short without #Shorts")
    if len(EMOJI.findall(t)) > rules["max_title_emojis"]:
        e.append(f"more than {rules['max_title_emojis']} emojis in title")
    if len(HASHTAG.findall(t)) > rules["max_title_hashtags"]:
        e.append(f"more than {rules['max_title_hashtags']} hashtags in title")
    if tags_length(meta.get("tags", [])) > 500:
        e.append("tags are over 500 chars")
    for lang in rules["localizations"]:
        loc = meta.get("localizations", {}).get(lang, {})
        if not loc.get("title") or not loc.get("description"):
            e.append(f"missing {lang} translation")
        elif len(loc["title"]) > 100:
            e.append(f"{lang} title is over 100 chars")
    for name, other in others:
        r = difflib.SequenceMatcher(None, t.lower(), other.lower()).ratio()
        if r > rules["max_title_similarity"]:
            e.append(f"title is {r:.0%} similar to {name}")
    return e
