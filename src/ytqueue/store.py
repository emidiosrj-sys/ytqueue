"""Filesystem side: queue/<kind>/<video> with sidecars <stem>.meta.json, <stem>.jpg (thumbnail), etc."""
import datetime as dt
import json
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm")
SIDECARS = (".meta.json", ".info.json", ".sheet.jpg", ".jpg", ".png")


def read_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8-sig"))


def write_json(p: Path, data: dict) -> None:
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def sidecar(video: Path, suffix: str) -> Path:
    return video.with_name(video.stem + suffix)


def videos(cfg: dict) -> Iterator[tuple[str, Path]]:
    for kind in cfg["kinds"]:
        for v in sorted((cfg["queue_dir"] / kind).glob("*")):
            if v.suffix.lower() in VIDEO_EXT:
                yield kind, v


def sent_titles(cfg: dict) -> list[tuple[str, str]]:
    return [(p.name, read_json(p).get("title", "")) for p in cfg["sent_dir"].glob("**/*.meta.json")]


def taken_slots(cfg: dict) -> set[dt.datetime]:
    """Publish times already used, by uploaded videos (receipts) or queued ones."""
    out = set()
    for p in cfg["sent_dir"].glob("**/*.upload.json"):
        if at := read_json(p).get("status", {}).get("publishAt"):
            out.add(dt.datetime.fromisoformat(at.replace("Z", "+00:00")))
    for _, v in videos(cfg):
        m = sidecar(v, ".meta.json")
        if m.exists() and (at := read_json(m).get("publish_at")):
            out.add(dt.datetime.fromisoformat(at))
    return out


def probe(video: Path) -> tuple[float, int, int]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", str(video)],
                         capture_output=True, text=True, check=True).stdout
    s = json.loads(out)
    return float(s["format"]["duration"]), s["streams"][0]["width"], s["streams"][0]["height"]


def prepare(kind: str, video: Path, cfg: dict) -> Path:
    """Write <stem>.info.json and a 3x2 contact sheet, so a person or an LLM can write the metadata."""
    dur, w, h = probe(video)
    sheet = sidecar(video, ".sheet.jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf",
                    f"fps=6/{max(dur, 1):.2f},scale=320:-2,tile=3x2", "-frames:v", "1", str(sheet)], check=True)
    info = sidecar(video, ".info.json")
    write_json(info, {"file": video.name, "kind": kind, "duration_s": round(dur, 1), "resolution": f"{w}x{h}",
                      "vertical_short": dur <= 180 and h > w, "category_id": cfg["kinds"][kind]["category_id"],
                      "contact_sheet": sheet.name})
    return info


def archive(video: Path, cfg: dict, receipt: dict) -> Path:
    """Write the receipt BEFORE moving files, so a video that went up is never uploaded twice."""
    dest = cfg["sent_dir"] / str(dt.date.today())
    dest.mkdir(parents=True, exist_ok=True)
    write_json(dest / f"{video.stem}.upload.json", receipt)
    for f in [video, *(sidecar(video, s) for s in SIDECARS)]:
        if f.exists():
            shutil.move(str(f), dest / f.name)
    return dest
