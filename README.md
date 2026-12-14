# ytqueue

**Lint, schedule and upload a folder of YouTube videos from the command line.**

Drop finished videos into `queue/<kind>/`, write a small `<video>.meta.json` next to each one (by hand or with an LLM), and ytqueue will:

- **lint** the metadata against YouTube's hard limits (title 100 chars, description 5000, tags 500, no `<` `>`) and your own channel rules (mobile title length, hashtag count, `#Shorts`, required disclaimers, translations, near-duplicate titles);
- **schedule** each video into the next free publish slot of its kind, never two videos at the same instant;
- **upload** everything that passes, resumable, as private/scheduled, with the custom thumbnail and the "altered or synthetic content" label set correctly;
- keep a **receipt** for every upload and move the files to `sent/`, so nothing is ever uploaded twice.

It came out of the daily workflow of a small channel that publishes several AI-assisted shorts a day, where hand-uploading in YouTube Studio was the bottleneck.

## Install

```bash
pip install git+https://github.com/emidiosrj-sys/ytqueue
```

You also need `ffmpeg`/`ffprobe` on your PATH for `ytqueue prepare`.

## Quick start

```bash
ytqueue init            # creates ytqueue.json and queue/<kind>/ folders
# copy clip.mp4 (+ optional clip.jpg thumbnail) into queue/shorts/
ytqueue prepare         # writes clip.info.json + clip.sheet.jpg (6 frames) to help write metadata
# write queue/shorts/clip.meta.json (see below)
ytqueue lint            # exit code 1 if anything is wrong: good for CI or a pre-upload hook
ytqueue schedule        # fills "publish_at"; use --dry-run to only preview
ytqueue upload --max 1  # first run opens a browser for Google login
```

### `<video>.meta.json`

```json
{
  "title": "Five minute stretch you can do at your desk",
  "description": "A quick routine for tight shoulders.\n\n#stretch #desk #shorts",
  "tags": ["desk stretch", "office workout"],
  "language": "en",
  "localizations": {"pt-BR": {"title": "Alongamento de 5 minutos na mesa", "description": "..."}}
}
```

Optional per-video overrides: `category_id`, `made_for_kids`, `synthetic_media`, `publish_at` (ISO 8601 with offset).

### `ytqueue.json`

```json
{
  "timezone": "-03:00",
  "start_after_hours": 3,
  "language": "en",
  "synthetic_media": false,
  "kinds": {
    "shorts": {"category_id": 22, "shorts": true, "slots": ["09:00", "12:30", "18:30"]},
    "long":   {"category_id": 27, "slots": ["18:00"], "required_phrases": ["Chapters"]}
  },
  "rules": {
    "title_mobile_max": 70,
    "hashtags_min": 3,
    "hashtags_max": 5,
    "required_phrases": ["made with AI"],
    "localizations": ["pt-BR"]
  }
}
```

Every rule has a default; see [`config.py`](src/ytqueue/config.py).

## Get your OAuth client

1. In Google Cloud Console, create a project and enable **YouTube Data API v3**.
2. Configure the OAuth consent screen (External, add yourself as a test user).
3. Create an **OAuth client ID** of type *Desktop app* and download the JSON.
4. Save it as `credentials/client_secret.json` next to `ytqueue.json`.

The refresh token is stored in `credentials/token.json`. Both are in `.gitignore`: never commit them.

Notes: uploads through unverified API projects may be locked to private by YouTube until the project passes an audit; custom thumbnails need a phone-verified channel (ytqueue keeps going if the thumbnail is refused).

## Development

```bash
pip install -e ".[dev]"
pytest --cov=ytqueue
```

Issues and pull requests are welcome.

---

## Em português

O **ytqueue** confere, agenda e envia uma pasta de vídeos para o YouTube pela linha de comando. Você coloca os vídeos em `queue/<tipo>/`, escreve um `<video>.meta.json` ao lado de cada um, roda `ytqueue lint` para conferir as regras, `ytqueue schedule` para dar data e hora em horários livres e `ytqueue upload` para enviar como privado ou agendado, com capa e o selo de conteúdo sintético. Cada envio gera um recibo e o vídeo vai para `sent/`, então nada é enviado duas vezes.

## License

MIT
