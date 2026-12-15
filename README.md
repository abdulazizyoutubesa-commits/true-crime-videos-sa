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
| `thumbnail_text` | 0–4 words, not a copy of the title |
| `description` | summary + `Sources:` list with URLs + hashtags |
| `tags` | 6–12 strings |
| `sources` | URLs actually used |
| `scenes` | 30–40 scenes, ~2,000–2,300 narration words in total (see Story structure) |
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

## Story structure (long video, ~14–16 min, ~2,000–2,300 words)

| share of runtime | stage | goal |
|---|---|---|
| first ~20 s | Hook | open on the most intriguing true detail — no greeting, no channel intro, no "subscribe" |
| ~5% | Why this case is strange | state the central question |
| ~12% | The people | who they were, so viewers care |
| ~12% | The mystery begins | the crime / disappearance |
| ~12% | First discovery | renew curiosity |
| ~15% | Complications | dead ends, false leads, con men |
| ~15% | Evidence & contradictions | let the viewer weigh it |
| ~15% | The main reveal | the break / arrest / verdict (or, if unsolved, the strongest facts) |
| ~8% | Ending & analysis | what it meant, what changed |
| last ~20 s | Question to viewers + channel promise | e.g. "After all this evidence, do you think the whole truth came out?" then "Here we open the case files everyone thought were closed." |

If the sources only support a shorter episode, make it shorter — never pad or invent.

**Titles** make the viewer want to know, without giving the ending away, and must stay true to the record
("The $10 Bill That Cracked the Crime of the Century", not "Lindbergh kidnapping story").
**Thumbnail text** is 0–4 words, complements the title instead of repeating it.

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
