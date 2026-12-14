"""ytqueue: init | prepare | lint | schedule | upload."""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from . import config, lint, schedule, store

EXAMPLE = {
    "timezone": "-03:00",
    "start_after_hours": 3,
    "language": "en",
    "made_for_kids": False,
    "synthetic_media": False,
    "kinds": {
        "shorts": {"category_id": 22, "shorts": True, "slots": ["09:00", "12:30", "18:30"]},
        "long": {"category_id": 27, "slots": ["18:00"], "required_phrases": ["Chapters"]},
    },
    "rules": {"required_phrases": [], "localizations": []},
}


def metas(cfg: dict) -> list[tuple[str, Path, dict]]:
    out = []
    for kind, v in store.videos(cfg):
        m = store.sidecar(v, ".meta.json")
        if m.exists():
            out.append((kind, v, store.read_json(m)))
    return out


def problems(cfg: dict) -> dict[Path, list[str]]:
    items, sent = metas(cfg), store.sent_titles(cfg)
    return {v: lint.check(meta, cfg["rules"], cfg["kinds"][kind],
                          sent + [(o.name, om.get("title", "")) for _, o, om in items if o != v])
            for kind, v, meta in items}


def cmd_init(path: Path, _args) -> int:
    if path.exists():
        print(f"{path} already exists")
    else:
        path.write_text(json.dumps(EXAMPLE, indent=1), encoding="utf-8")
        print(f"created {path}: edit kinds, slots and rules")
    cfg = config.load(path)
    for kind in cfg["kinds"]:
        (cfg["queue_dir"] / kind).mkdir(parents=True, exist_ok=True)
    print(f"drop videos into {cfg['queue_dir']}/<kind>/")
    return 0


def cmd_prepare(path: Path, _args) -> int:
    cfg = config.load(path)
    for kind, v in store.videos(cfg):
        if not store.sidecar(v, ".info.json").exists():
            print("info:", store.prepare(kind, v, cfg).name)
    missing = [v.name for _, v in store.videos(cfg) if not store.sidecar(v, ".meta.json").exists()]
    print(f"{len(missing)} video(s) still need <name>.meta.json", *missing, sep="\n  ")
    return 0


def cmd_lint(path: Path, _args) -> int:
    found = problems(config.load(path))
    for v, errs in found.items():
        print(("ERROR " if errs else "OK    ") + v.name, *(f"  - {e}" for e in errs), sep="\n" if errs else "")
    return 1 if any(found.values()) else 0


def cmd_schedule(path: Path, args) -> int:
    cfg = config.load(path)
    tz = schedule.parse_offset(cfg["timezone"])
    start = dt.datetime.now(tz) + dt.timedelta(hours=cfg["start_after_hours"])
    pending = {k: [] for k in cfg["kinds"]}
    files = {}
    for kind, v, meta in metas(cfg):
        if not meta.get("publish_at"):
            pending[kind].append(v.name)
            files[v.name] = (store.sidecar(v, ".meta.json"), meta, kind)
    slots = schedule.plan(pending, {k: c["slots"] for k, c in cfg["kinds"].items()}, start, store.taken_slots(cfg))
    for name, t in slots.items():
        m, meta, kind = files[name]
        print(f"{t:%a %d/%m %H:%M}  {kind:10} {meta.get('title', name)[:60]}")
        if not args.dry_run:
            store.write_json(m, {**meta, "publish_at": t.isoformat()})
    print(f"{len(slots)} video(s) {'would be scheduled' if args.dry_run else 'scheduled'}")
    return 0


def cmd_upload(path: Path, args) -> int:
    from . import youtube

    cfg = config.load(path)
    found = problems(cfg)
    for v, errs in found.items():
        if errs:
            print(f"SKIPPED {v.name}", *(f"  - {e}" for e in errs), sep="\n")
    ready = [(v.parent.name, v) for v, errs in found.items() if not errs][:args.max]
    if not ready:
        print("nothing ready to upload")
        return 1 if found else 0
    yt = youtube.client(cfg)
    for kind, v in ready:
        print("uploading", v.name)
        r = youtube.upload(yt, v, cfg["kinds"][kind], cfg)
        print(f"  {r['url']}  ({r['status'].get('privacyStatus')}, publishAt={r['status'].get('publishAt', '-')})")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ytqueue", description="Lint, schedule and upload a folder of YouTube videos.")
    p.add_argument("-c", "--config", type=Path, default=Path("ytqueue.json"))
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="create ytqueue.json and the queue folders")
    sub.add_parser("prepare", help="probe videos and make contact sheets for writing metadata")
    sub.add_parser("lint", help="check every <video>.meta.json")
    s = sub.add_parser("schedule", help="give each queued video the next free publish slot")
    s.add_argument("--dry-run", action="store_true")
    u = sub.add_parser("upload", help="upload every video that passes lint (as private / scheduled)")
    u.add_argument("--max", type=int, default=None)
    args = p.parse_args(argv)
    cmds = {"init": cmd_init, "prepare": cmd_prepare, "lint": cmd_lint, "schedule": cmd_schedule, "upload": cmd_upload}
    try:
        return cmds[args.cmd](args.config, args)
    except config.ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
