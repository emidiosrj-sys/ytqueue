from ytqueue.config import DEFAULT_RULES
from ytqueue.lint import check, tags_length

GOOD = {"title": "Five minute stretch you can do at your desk",
        "description": "A quick routine. #stretch #desk #shorts",
        "tags": ["stretch", "office workout"]}
SHORTS = {"shorts": True}


def rules(**kw):
    return {**DEFAULT_RULES, **kw}


def test_valid_metadata_has_no_problems():
    assert check(GOOD, rules(), SHORTS) == []


def test_tags_length_quotes_tags_with_spaces():
    assert tags_length(["a", "b c"]) == 1 + 5 + 1
    assert tags_length([]) == 0


def test_title_limits():
    assert "title has 5 chars" in check({**GOOD, "title": "Short"}, rules(), SHORTS)[0]
    assert "cut on mobile" in check({**GOOD, "title": "x" * 80}, rules(), SHORTS)[0]


def test_angle_brackets_and_caps_are_rejected():
    errs = check({**GOOD, "title": "STRETCH <NOW> AT YOUR DESK"}, rules(), SHORTS)
    assert any("< or >" in e for e in errs) and any("all-caps" in e for e in errs)


def test_short_needs_shorts_hashtag_and_hashtag_count():
    errs = check({**GOOD, "description": "#a #b #c"}, rules(), SHORTS)
    assert errs == ["short without #Shorts"]
    assert check({**GOOD, "description": "#shorts"}, rules(), SHORTS)[0].startswith("1 hashtags")


def test_required_phrases_global_and_per_kind():
    errs = check(GOOD, rules(required_phrases=["made with AI"]), {**SHORTS, "required_phrases": ["Chapters"]})
    assert len(errs) == 2


def test_localizations():
    r = rules(localizations=["pt-BR"])
    assert check(GOOD, r, SHORTS) == ["missing pt-BR translation"]
    ok = {**GOOD, "localizations": {"pt-BR": {"title": "Alongamento", "description": "Rotina"}}}
    assert check(ok, r, SHORTS) == []


def test_near_duplicate_titles():
    errs = check(GOOD, rules(), SHORTS, [("old.meta.json", "Five minute stretch you can do at your desk!")])
    assert errs and "similar to old.meta.json" in errs[0]


def test_tags_over_500_chars():
    assert check({**GOOD, "tags": ["x" * 100] * 6}, rules(), SHORTS) == ["tags are over 500 chars"]
