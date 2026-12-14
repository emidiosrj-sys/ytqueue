import json

import pytest

from ytqueue import config, store
from ytqueue.cli import main
from ytqueue.youtube import body

META = {"title": "Five minute stretch you can do at your desk",
        "description": "A quick routine. #stretch #desk #shorts", "tags": ["stretch"]}


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["init"]) == 0
    video = tmp_path / "queue" / "shorts" / "clip.mp4"
    video.write_bytes(b"")
    (tmp_path / "queue" / "shorts" / "clip.meta.json").write_text(json.dumps(META), encoding="utf-8")
    return tmp_path


def test_missing_config_is_a_clear_error(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["lint"]) == 2
    assert "ytqueue init" in capsys.readouterr().err


def test_kind_without_slots_is_rejected(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"kinds": {"a": {"category_id": 1, "slots": []}}}))
    with pytest.raises(config.ConfigError):
        config.load(p)


def test_lint_passes_and_fails(project):
    assert main(["lint"]) == 0
    (project / "queue" / "shorts" / "clip.meta.json").write_text(json.dumps({**META, "title": "x"}))
    assert main(["lint"]) == 1


def test_schedule_dry_run_then_write(project):
    meta_file = project / "queue" / "shorts" / "clip.meta.json"
    assert main(["schedule", "--dry-run"]) == 0
    assert "publish_at" not in json.loads(meta_file.read_text())
    assert main(["schedule"]) == 0
    first = json.loads(meta_file.read_text())["publish_at"]
    assert main(["schedule"]) == 0  # already scheduled: untouched
    assert json.loads(meta_file.read_text())["publish_at"] == first


def test_archive_writes_receipt_and_moves_sidecars(project):
    cfg = config.load(project / "ytqueue.json")
    video = project / "queue" / "shorts" / "clip.mp4"
    (project / "queue" / "shorts" / "clip.jpg").write_bytes(b"")
    (project / "queue" / "shorts" / "clip2.mp4").write_bytes(b"")
    dest = store.archive(video, cfg, {"status": {"publishAt": "2026-01-05T21:00:00Z"}})
    assert sorted(p.name for p in dest.iterdir()) == ["clip.jpg", "clip.meta.json", "clip.mp4", "clip.upload.json"]
    assert (project / "queue" / "shorts" / "clip2.mp4").exists()
    assert len(store.taken_slots(cfg)) == 1


def test_body_uses_kind_defaults_and_meta_overrides(project):
    cfg = config.load(project / "ytqueue.json")
    b = body({**META, "publish_at": "2026-01-05T18:00:00-03:00", "language": "pt-BR"}, cfg["kinds"]["shorts"], cfg)
    assert b["snippet"]["categoryId"] == "22" and b["snippet"]["defaultLanguage"] == "pt-BR"
    assert b["status"] == {"privacyStatus": "private", "embeddable": True, "selfDeclaredMadeForKids": False,
                           "containsSyntheticMedia": False, "publishAt": "2026-01-05T18:00:00-03:00"}
