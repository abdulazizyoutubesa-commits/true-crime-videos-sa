# Case File Unsealed — production repo

Daily, fully automated pipeline for the YouTube channel **Case File Unsealed TV** (`@casefileunsealed-tv`).

```
research (FBI Famous Cases)  →  episodes/<slug>/episode.json
pipeline/render.py           →  long.mp4 (1920x1080) + short.mp4 (1080x1920) + thumb.jpg
git push                     →  public raw URLs (pinned to the commit SHA)
Zapier workflow              →  uploads both videos to YouTube
episodes/log.json            →  record of what was published
```

## Run one episode by hand

```bash
bash pipeline/setup.sh
python3 pipeline/render.py episodes/<slug>/episode.json /tmp/out/<slug>
```

## episode.json schema

| field | notes |
|---|---|
| `number` | "002", "003", … (next after the highest in log.json) |
| `slug` | `NNN-kebab-case-name` |
| `case` | exact case name as in queue.json |
| `title` | YouTube title, ≤ 100 chars |
| `thumbnail_text` | 2–5 words |
| `description` | summary + `Sources:` list with URLs + hashtags |
| `tags` | 6–12 strings |
| `sources` | URLs actually used |
| `scenes` | 20–28 scenes, ~1,200–1,500 narration words in total |
| `short.scenes` | 3–4 scenes, ≤ 120 narration words (must stay under 59 s) |

Scene types (every scene has `narration`):

- `title` — `heading`, `sub`
- `date` — `heading` (a date or a time), `sub` (place)
- `name` — `heading` (person), `sub` (role / one line)
- `card` — `heading`, `lines` (2–5 short facts)
- `quote` — `quote`, `source`, optional `label`
- `timeline` — `heading`, `events`: `[["1932", "…"], …]`
- `end` — `heading`, `sub`

Write numbers in narration as words where TTS could misread them ("nineteen thirty-two", "fifty thousand dollars").

## Editorial rules

- Facts only from the sources fetched for that episode; every name, date, place and amount must appear in them.
- Name someone as the perpetrator only if convicted (or officially closed by the FBI). For unsolved cases, name no suspect as guilty.
- No graphic detail about injuries or bodies; no photos of real people.
- Neutral tone about victims and their families.

## Publishing

Zapier workflow **Case File Unsealed - Publish Episode** (`01a2794c-7b31-7fb0-8fb5-91fd6c927213`, run on demand) takes:
`title, description, tags, video_url, short_url, short_title, short_description, privacy`.
Videos are never committed to `main`. Each episode's `long.mp4`, `short.mp4` and `thumb.jpg` go on their own
orphan branch `ep-<slug>` (so `main` stays small), and the URLs are pinned to that commit's SHA, e.g.
`https://raw.githubusercontent.com/abdulazizyoutubesa-commits/true-crime-videos-sa/<SHA>/long.mp4`.
(raw.githubusercontent.com caches 404s for a few minutes, so always use the SHA, never the branch name.)
