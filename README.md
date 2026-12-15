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
| `theme` | the theme shared by the 3 cases |
| `title` | YouTube title, ≤ 100 chars |
| `thumbnail_text` | 0–4 words, not a copy of the title |
| `description` | summary + `Sources:` list with URLs + hashtags |
| `tags` | 6–12 strings |
| `sources` | URLs actually used |
| `cases` | the 3 case names (exactly as in queue.json) |
| `scenes` | 45–60 scenes, ~3,000–3,400 narration words in total (see Format) |
| `short.scenes` | 3–4 scenes, ≤ 120 narration words (must stay under 59 s) |

Scene types (every scene has `narration`):

- `title` — `heading`, `sub`, optional `kicker` (e.g. "CASE 2 OF 3")
- `date` — `heading` (a date or a time), `sub` (place)
- `name` — `heading` (person), `sub` (role / one line)
- `card` — `heading`, `lines` (2–5 short facts)
- `quote` — `quote`, `source`, optional `label`
- `timeline` — `heading`, `events`: `[["1932", "…"], …]`
- `end` — `heading`, `sub`

Write numbers in narration as words where TTS could misread them ("nineteen thirty-two", "fifty thousand dollars").

## Format — 3 TRUE cases per episode (Mr. Nightmare-style compilation)

Every episode is **3 real cases on one theme** (kidnappings, heists, spies, 1930s gangsters, escapes…),
~22–25 min, ~3,000–3,400 narration words, 45–60 scenes. Uploads: Tue, Sat, Sun.

| part | content |
|---|---|
| Cold open (~30 s) | the single most intriguing TRUE detail from case 1, then one line teasing cases 2 and 3 — no greeting, no "subscribe" |
| Case 1 / 2 / 3 (~7 min each) | starts with a `title` scene whose `kicker` is "CASE 1 OF 3" etc. Inside each case: hook → the people → the crime / mystery → investigation & false leads → evidence & contradictions → the break / verdict (or, if unsolved, the strongest facts) → one-line aftermath |
| Ending (~30 s) | `end` scene: a question to viewers tied to the episode ("Which of these three cases do you think came closest to never being solved?") + the promise "Here we open the case files everyone thought were closed." |

Order the cases so the strongest one is last. If the sources only support shorter cases, make them shorter — never pad or invent.

**Title formula:** `3 <Disturbing|Chilling|Terrifying|Bizarre|Unsettling> TRUE <theme> Cases <hook>` —
e.g. "3 Chilling TRUE Kidnapping Cases the FBI Solved With One Tiny Clue". Must stay true to the record.
**Thumbnail text:** 0–4 words that complement the title (e.g. "ONE CLUE.", "NEVER FOUND").

## Voice

Kokoro `am_onyx` ("Deep 5 - onyx", chosen by the channel owner), speed 0.88, then `VOICE_FX` in render.py:
pitch down ~2 semitones, heavy lows, compression, **no echo or reverb** (the owner asked for a dry voice).
Change `VOICE` / `VOICE_FX` in render.py to change the voice.

## Music & effects

- `pipeline/music.py` composes a royalty-free mystery bed per episode (dark minor pads, sparse piano, sub drone, wind;
  the progression changes with the episode number). It sits ~20 dB under the narration.
- `pipeline/fx.py` adds light background effects: a looping dust layer on every scene (screen-blended in RGB), plus
  per scene type — `title`: old-film flicker · `date`: a bulb that dips now and then · `name`/`end`: a slowly breathing
  spotlight · `card`/`quote`/`timeline`: a very soft light drift. A 24-minute episode renders in ~65–70 minutes.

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
