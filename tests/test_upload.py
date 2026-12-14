import json
from types import SimpleNamespace

import googleapiclient.http
import pytest

from ytqueue import youtube
from ytqueue.cli import main

META = {"title": "Five minute stretch you can do at your desk",
        "description": "A quick routine. #stretch #desk #shorts", "tags": ["stretch"]}


class FakeYouTube:
    def __init__(self, thumb_error=None):
        self.calls, self.thumb_error = [], thumb_error

    def videos(self):
        return self

    def thumbnails(self):
        return self

    def insert(self, **kw):
        self.calls.append(("insert", kw["body"]))
        return SimpleNamespace(next_chunk=lambda: (None, {"id": "abc123", "status": {"privacyStatus": "private"}}))

    def update(self, **kw):
        self.calls.append(("update", kw["body"]))
        return SimpleNamespace(execute=lambda: None)

    def set(self, **kw):
        self.calls.append(("thumbnail", kw["videoId"]))

        def run():
            if self.thumb_error:
                raise self.thumb_error
        return SimpleNamespace(execute=run)


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(googleapiclient.http, "MediaFileUpload",
                        lambda *a, **k: SimpleNamespace(stream=lambda: SimpleNamespace(close=lambda: None)))
    main(["init"])
    cfg = json.loads((tmp_path / "ytqueue.json").read_text())
    (tmp_path / "ytqueue.json").write_text(json.dumps({**cfg, "synthetic_media": True}))
    q = tmp_path / "queue" / "shorts"
    (q / "clip.mp4").write_bytes(b"")
    (q / "clip.jpg").write_bytes(b"")
    (q / "clip.meta.json").write_text(json.dumps(META))
    (q / "bad.mp4").write_bytes(b"")
    (q / "bad.meta.json").write_text(json.dumps({**META, "title": "x"}))
    return tmp_path


def test_upload_skips_bad_files_sets_label_and_thumbnail(project, monkeypatch, capsys):
    yt = FakeYouTube()
    monkeypatch.setattr(youtube, "client", lambda cfg: yt)
    assert main(["upload"]) == 0
    assert [c[0] for c in yt.calls] == ["insert", "update", "thumbnail"]
    assert yt.calls[1][1]["status"]["containsSyntheticMedia"] is True
    out = capsys.readouterr().out
    assert "SKIPPED bad.mp4" in out and "https://youtu.be/abc123" in out
    assert not (project / "queue" / "shorts" / "clip.mp4").exists()
    assert (project / "queue" / "shorts" / "bad.mp4").exists()
    receipt = next(project.glob("sent/*/clip.upload.json"))
    assert json.loads(receipt.read_text())["video_id"] == "abc123"


def test_thumbnail_failure_does_not_fail_upload(project, monkeypatch, capsys):
    monkeypatch.setattr(youtube, "client", lambda cfg: FakeYouTube(thumb_error=RuntimeError("not verified")))
    assert main(["upload", "--max", "1"]) == 0
    assert "thumbnail not set: not verified" in capsys.readouterr().out


def test_nothing_ready(project, monkeypatch):
    (project / "queue" / "shorts" / "clip.mp4").unlink()
    (project / "queue" / "shorts" / "clip.meta.json").unlink()
    monkeypatch.setattr(youtube, "client", lambda cfg: pytest.fail("must not log in"))
    assert main(["upload"]) == 1


def test_missing_client_secret_explains_what_to_do(tmp_path):
    with pytest.raises(SystemExit, match="client_secret.json"):
        youtube.credentials(tmp_path)
