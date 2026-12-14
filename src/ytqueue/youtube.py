"""YouTube Data API v3: OAuth login, request body, resumable upload."""
import datetime as dt
from pathlib import Path

from . import store

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"]
CHUNK = 8 * 1024 * 1024


def credentials(cred_dir: Path):
    """Browser login once; the refresh token is kept in <credentials_dir>/token.json."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    secret, token = cred_dir / "client_secret.json", cred_dir / "token.json"
    cred = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None
    if cred and cred.expired and cred.refresh_token:
        cred.refresh(Request())
    elif not cred or not cred.valid:
        if not secret.exists():
            raise SystemExit(f"Missing {secret}. See README: 'Get your OAuth client'.")
        cred = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES).run_local_server(port=0)
    cred_dir.mkdir(parents=True, exist_ok=True)
    token.write_text(cred.to_json(), encoding="utf-8")
    return cred


def client(cfg: dict):
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=credentials(cfg["credentials_dir"]))


def body(meta: dict, kind: dict, cfg: dict) -> dict:
    lang = meta.get("language", cfg["language"])
    status = {"privacyStatus": "private", "embeddable": True,
              "selfDeclaredMadeForKids": meta.get("made_for_kids", cfg["made_for_kids"]),
              "containsSyntheticMedia": meta.get("synthetic_media", cfg["synthetic_media"])}
    if meta.get("publish_at"):
        status["publishAt"] = meta["publish_at"]
    return {"snippet": {"title": meta["title"], "description": meta["description"], "tags": meta.get("tags", []),
                        "categoryId": str(meta.get("category_id", kind["category_id"])),
                        "defaultLanguage": lang, "defaultAudioLanguage": lang},
            "status": status, "localizations": meta.get("localizations", {})}


def upload(yt, video: Path, kind: dict, cfg: dict) -> dict:
    from googleapiclient.http import MediaFileUpload

    meta = store.read_json(store.sidecar(video, ".meta.json"))
    req_body = body(meta, kind, cfg)
    media = MediaFileUpload(str(video), chunksize=CHUNK, resumable=True)
    req = yt.videos().insert(part="snippet,status,localizations", body=req_body, media_body=media)
    resp = None
    try:
        while resp is None:
            prog, resp = req.next_chunk()
            if prog:
                print(f"  {int(prog.progress() * 100)}%", end="\r")
    finally:
        media.stream().close()
    vid = resp["id"]
    thumbs = [p for p in (store.sidecar(video, ".jpg"), store.sidecar(video, ".png")) if p.exists()]
    receipt = {"video_id": vid, "url": f"https://youtu.be/{vid}", "kind": video.parent.name, "title": meta["title"],
               "status": resp["status"], "uploaded_at": dt.datetime.now().isoformat(timespec="seconds")}
    dest = store.archive(video, cfg, receipt)
    if req_body["status"]["containsSyntheticMedia"] and not resp["status"].get("containsSyntheticMedia"):
        # videos.insert ignores this flag; only videos.update stores the "altered or synthetic" label
        keep = ("privacyStatus", "publishAt", "selfDeclaredMadeForKids", "embeddable", "license", "publicStatsViewable")
        st = {k: resp["status"][k] for k in keep if k in resp["status"]}
        yt.videos().update(part="status", body={"id": vid, "status": {**st, "containsSyntheticMedia": True}}).execute()
    if thumbs:
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(dest / thumbs[0].name))).execute()
        except Exception as e:  # custom thumbnails need a phone-verified channel; the upload itself succeeded
            print(f"  thumbnail not set: {str(e)[:150]}")
    return receipt
