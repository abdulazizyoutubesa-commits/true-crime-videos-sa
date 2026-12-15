#!/usr/bin/env python3
"""Case File Unsealed renderer.

Usage:  python3 render.py episode.json OUTDIR [--only long|short]

Builds, from one episode JSON (schema in README.md):
  OUTDIR/long.mp4   1920x1080 narrated episode with burned-in captions
  OUTDIR/short.mp4  1080x1920 vertical Short (if "short" is present)
  OUTDIR/thumb.jpg  1280x720 thumbnail
Everything is drawn with cairo; narration is Kokoro TTS (local, free).
"""
import json, math, os, re, subprocess, sys, random, shutil
import numpy as np
import cairocffi as cairo
import soundfile as sf
import fx
import music

CACHE = os.path.expanduser("~/.cache/cfu")
HERE = os.path.dirname(os.path.abspath(__file__))
VOICE = "am_onyx"      # deep US male (chosen by the channel owner: "Deep 5 - onyx")
SPEED = 0.88
# deep, dry narration: pitch down ~2 semitones (tempo kept), heavy lows, softer highs, compression — NO echo/reverb
VOICE_FX = ("asetrate=24000*0.89,aresample=24000,atempo=1.1236,"
            "equalizer=f=100:t=q:w=1.2:g=5,equalizer=f=250:t=q:w=1:g=2,equalizer=f=4000:t=q:w=1:g=-3,"
            "acompressor=threshold=-22dB:ratio=3:attack=8:release=180")
SR = 24000
FPS = 30
PAN = 1.06            # scene images are drawn 6% larger, then slowly panned

BG = (0.055, 0.059, 0.067)
PAPER = (0.92, 0.89, 0.81)
MANILA = (0.79, 0.65, 0.42)
RED = (0.72, 0.13, 0.11)
INK = (0.93, 0.90, 0.84)
DARK_INK = (0.13, 0.12, 0.11)

_kokoro = None


def tts(text):
    import hashlib
    key = hashlib.sha1(f"{VOICE}|{SPEED}|{text}".encode()).hexdigest()
    cache = os.path.join(CACHE, "tts", key + ".npy")
    if os.path.exists(cache):
        return np.load(cache)
    a = _tts(text)
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    np.save(cache, a)
    return a


def _tts(text):
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(f"{CACHE}/kokoro.onnx", f"{CACHE}/voices.bin")
    samples, sr = _kokoro.create(text, voice=VOICE, speed=SPEED, lang="en-us")
    assert sr == SR
    return samples.astype(np.float32)


def sentences(text):
    parts = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"“])', text.strip())
    return [p.strip() for p in parts if p.strip()]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-3000:])
        raise SystemExit(f"command failed: {cmd[:6]}")


# ---------------------------------------------------------------- drawing
def font(ctx, fam, size, bold=False):
    ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)


def tw(ctx, s):
    return ctx.text_extents(s)[4]


def wrap(ctx, text, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if tw(ctx, t) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_lines(ctx, fam, text, maxw, maxh, start, minsize, lh=1.05):
    size = start
    while True:
        font(ctx, fam, size)
        lines = wrap(ctx, text, maxw)
        if (len(lines) * size * lh <= maxh and all(tw(ctx, l) <= maxw for l in lines)) or size <= minsize:
            return size, lines
        size = int(size * 0.92)


def centered(ctx, s, cx, y):
    ctx.move_to(cx - tw(ctx, s) / 2, y); ctx.show_text(s)


def background(ctx, W, H, seed):
    g = cairo.RadialGradient(W / 2, H / 2, 0, W / 2, H / 2, max(W, H) * 0.75)
    g.add_color_stop_rgb(0, 0.105, 0.105, 0.12)
    g.add_color_stop_rgb(1, *BG)
    ctx.set_source(g); ctx.paint()
    rng = random.Random(seed)
    u = min(W, H) / 1080
    y = 50 * u
    while y < H:
        x = 30 * u
        while x < W:
            seg = rng.randint(int(70 * u), int(330 * u))
            if rng.random() < 0.18:
                ctx.rectangle(x, y - 20 * u, seg, 26 * u); ctx.set_source_rgba(0, 0, 0, 0.5); ctx.fill()
            else:
                ctx.rectangle(x, y - 11 * u, seg, 5 * u); ctx.set_source_rgba(*INK, 0.04); ctx.fill()
            x += seg + rng.randint(int(12 * u), int(28 * u))
        y += 56 * u


def vignette(ctx, W, H):
    g = cairo.RadialGradient(W / 2, H / 2, min(W, H) * 0.35, W / 2, H / 2, max(W, H) * 0.72)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.55)
    ctx.set_source(g); ctx.paint()


def stamp(ctx, cx, cy, word, size, angle):
    ctx.save(); ctx.translate(cx, cy); ctx.rotate(angle)
    font(ctx, "Bebas Neue", size)
    w = tw(ctx, word); th = size * 0.72
    bw, bh = w + size * 0.56, th + size * 0.45
    lw = size * 0.07
    ctx.set_source_rgba(*RED, 0.92)
    ctx.set_line_width(lw); ctx.rectangle(-bw / 2, -bh / 2, bw, bh); ctx.stroke()
    ctx.set_line_width(lw * 0.45)
    ctx.rectangle(-bw / 2 + lw * 1.6, -bh / 2 + lw * 1.6, bw - lw * 3.2, bh - lw * 3.2); ctx.stroke()
    ctx.move_to(-w / 2, th / 2); ctx.show_text(word)
    ctx.restore()


def paper(ctx, x, y, w, h, angle, seed):
    ctx.save(); ctx.translate(x + w / 2, y + h / 2); ctx.rotate(angle)
    ctx.rectangle(-w / 2 + 14, -h / 2 + 18, w, h); ctx.set_source_rgba(0, 0, 0, 0.45); ctx.fill()
    lg = cairo.LinearGradient(0, -h / 2, 0, h / 2)
    lg.add_color_stop_rgb(0, *PAPER); lg.add_color_stop_rgb(1, 0.86, 0.82, 0.73)
    ctx.rectangle(-w / 2, -h / 2, w, h); ctx.set_source(lg); ctx.fill()
    rng = random.Random(seed)
    for _ in range(int(w * h / 9000)):       # paper specks
        ctx.arc(rng.uniform(-w / 2, w / 2), rng.uniform(-h / 2, h / 2), rng.uniform(0.6, 1.8), 0, 6.3)
        ctx.set_source_rgba(0.4, 0.33, 0.22, rng.uniform(0.05, 0.18)); ctx.fill()
    ctx.restore()


def grain(surf, strength=7, seed=0):
    surf.flush()
    W, H = surf.get_width(), surf.get_height()
    a = np.ndarray((H, W, 4), np.uint8, surf.get_data())
    n = np.random.default_rng(seed).integers(-strength, strength + 1, (H, W, 1), dtype=np.int16)
    a[..., :3] = np.clip(a[..., :3].astype(np.int16) + n, 0, 255).astype(np.uint8)
    surf.mark_dirty()


def draw_scene(scene, W, H, idx, meta, path):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    background(ctx, W, H, seed=idx * 7 + 3)
    vertical = H > W
    u = min(W, H) / 1080 * (1.18 if vertical else 1.0)
    cx = W / 2
    # keep everything inside the area that stays visible after panning
    sw, sh = W / PAN, H / PAN
    left, top = (W - sw) / 2, (H - sh) / 2
    t = scene.get("type", "card")

    if t == "title":
        font(ctx, "Special Elite", 40 * u); ctx.set_source_rgb(*RED)
        centered(ctx, scene.get("kicker") or f"CASE FILE No. {meta.get('number', '001')}", cx, top + sh * (0.30 if vertical else 0.24))
        size, lines = fit_lines(ctx, "Bebas Neue", scene["heading"].upper(), sw * 0.86, sh * 0.38,
                                int(190 * u), int(90 * u), 0.95)
        ctx.set_source_rgb(*INK)
        y0 = top + sh * (0.36 if vertical else 0.30) + size * 0.85
        for i, l in enumerate(lines):
            centered(ctx, l, cx, y0 + i * size * 0.95)
        yend = y0 + (len(lines) - 1) * size * 0.95
        if scene.get("sub"):
            font(ctx, "Special Elite", 40 * u); ctx.set_source_rgba(*INK, 0.85)
            centered(ctx, scene["sub"], cx, yend + 85 * u)
        stamp(ctx, cx + sw * (0.24 if vertical else 0.30), y0 - size * 0.95, "UNSEALED", 90 * u, 0.12)

    elif t == "date":
        ctx.set_source_rgba(*RED, 0.9)
        ctx.rectangle(cx - sw * 0.32, H / 2 - 150 * u, sw * 0.64, 4 * u); ctx.fill()
        ctx.rectangle(cx - sw * 0.32, H / 2 + 150 * u, sw * 0.64, 4 * u); ctx.fill()
        size, lines = fit_lines(ctx, "Bebas Neue", scene["heading"].upper(), sw * 0.8, 200 * u, int(170 * u), int(80 * u))
        ctx.set_source_rgb(*INK)
        for i, l in enumerate(lines):
            centered(ctx, l, cx, H / 2 + size * 0.3 - (len(lines) - 1) * size * 0.5 + i * size)
        if scene.get("sub"):
            font(ctx, "Special Elite", 44 * u); ctx.set_source_rgb(*RED)
            centered(ctx, scene["sub"].upper(), cx, H / 2 + 230 * u)

    elif t == "name":
        size, lines = fit_lines(ctx, "Bebas Neue", scene["heading"].upper(), sw * 0.8, 260 * u, int(150 * u), int(80 * u))
        ctx.set_source_rgb(*INK)
        y = H / 2 - (len(lines) - 1) * size * 0.5
        for i, l in enumerate(lines):
            centered(ctx, l, cx, y + i * size)
        bw = max(tw(ctx, l) for l in lines) + 80 * u
        ctx.set_source_rgb(*RED); ctx.set_line_width(5 * u)
        ytop = y - size * 0.95; ybot = y + (len(lines) - 1) * size + size * 0.3
        for sx in (-1, 1):
            x = cx + sx * bw / 2
            ctx.move_to(x - sx * 40 * u, ytop); ctx.line_to(x, ytop); ctx.line_to(x, ybot); ctx.line_to(x - sx * 40 * u, ybot); ctx.stroke()
        if scene.get("sub"):
            font(ctx, "Special Elite", 42 * u); ctx.set_source_rgba(*INK, 0.85)
            for i, l in enumerate(wrap(ctx, scene["sub"], sw * 0.8)):
                centered(ctx, l, cx, ybot + 90 * u + i * 52 * u)

    elif t in ("card", "quote", "timeline"):
        pw = sw * (0.88 if vertical else 0.72)
        maxph = sh * (0.62 if vertical else 0.74)
        pad = 64 * u
        inner = pw - 2 * pad
        label = scene.get("label") or {"card": "CASE NOTES", "quote": "FROM THE RECORD", "timeline": "TIMELINE"}[t]
        # ---- measure: pick the largest sizes that fit, then size the paper to the content
        hs, hl = (0, [])
        if scene.get("heading"):
            hs, hl = fit_lines(ctx, "Bebas Neue", scene["heading"].upper(), inner, 200 * u, int(104 * u), int(60 * u))
        head_h = 120 * u + (len(hl) * hs + 36 * u if hl else 0)
        avail = maxph - head_h - pad
        if t == "quote":
            q = "\u201c" + scene["quote"].strip('"\u201c\u201d') + "\u201d"
            bs, body = fit_lines(ctx, "Special Elite", q, inner, avail - 80 * u, int(70 * u), int(34 * u), 1.35)
            body_h = len(body) * bs * 1.35 + (80 * u if scene.get("source") else 0)
        else:
            items = scene.get("lines", [])
            if t == "timeline":
                items = [f"{a}  \u2014  {b}" for a, b in scene.get("events", [])]
            bs = int(60 * u)
            while True:
                font(ctx, "Special Elite", bs)
                body = [(i, l) for i, it in enumerate(items) for l in wrap(ctx, it, inner - 54 * u)]
                body_h = len(body) * bs * 1.38 + (len(items) - 1) * bs * 0.55
                if body_h <= avail or bs <= 28 * u:
                    break
                bs = int(bs * 0.93)
        ph = min(maxph, head_h + body_h + pad + 10 * u)
        px, py = cx - pw / 2, H * (0.40 if vertical else 0.46) - ph / 2
        ang = (-0.012, 0.009, -0.006)[idx % 3]
        paper(ctx, px, py, pw, ph, ang, idx)
        ctx.save(); ctx.translate(cx, py + ph / 2); ctx.rotate(ang); ctx.translate(-pw / 2, -ph / 2)
        font(ctx, "Special Elite", 32 * u); ctx.set_source_rgba(*RED, 0.95)
        ctx.move_to(pad, pad + 20 * u); ctx.show_text(label)
        ctx.rectangle(pad, pad + 40 * u, inner, 2.5 * u); ctx.fill()
        ctx.set_source_rgb(*DARK_INK)
        y = pad + 120 * u
        if hl:
            font(ctx, "Bebas Neue", hs)
            for l in hl:
                ctx.move_to(pad, y + hs * 0.25); ctx.show_text(l); y += hs
            y += 36 * u
        if t == "quote":
            font(ctx, "Special Elite", bs)
            for l in body:
                ctx.move_to(pad, y + bs * 0.6); ctx.show_text(l); y += bs * 1.35
            if scene.get("source"):
                font(ctx, "Special Elite", 30 * u); ctx.set_source_rgba(*RED, 0.95)
                ctx.move_to(pad, y + 45 * u); ctx.show_text("\u2014 " + scene["source"])
        else:
            font(ctx, "Special Elite", bs)
            last = -1
            for i, l in body:
                if i != last:
                    if last != -1:
                        y += bs * 0.55
                    ctx.set_source_rgb(*RED); ctx.arc(pad + 12 * u, y + bs * 0.3, 8 * u, 0, 6.3); ctx.fill()
                    ctx.set_source_rgb(*DARK_INK); last = i
                ctx.move_to(pad + 54 * u, y + bs * 0.62); ctx.show_text(l); y += bs * 1.38
        ctx.restore()

    elif t == "end":
        logo = cairo.ImageSurface.create_from_png(os.path.join(HERE, "assets", "logo.png"))
        s = (320 * u) / logo.get_width()
        ctx.save(); ctx.translate(cx - 160 * u, H / 2 - 330 * u); ctx.scale(s, s)
        ctx.arc(400, 400, 400, 0, 6.3); ctx.clip(); ctx.set_source_surface(logo, 0, 0); ctx.paint(); ctx.restore()
        size, lines = fit_lines(ctx, "Bebas Neue", (scene.get("heading") or "Subscribe for the next case file").upper(),
                                sw * 0.85, 260 * u, int(110 * u), int(60 * u))
        ctx.set_source_rgb(*INK)
        for i, l in enumerate(lines):
            centered(ctx, l, cx, H / 2 + 120 * u + i * size)
        if scene.get("sub"):
            font(ctx, "Special Elite", 38 * u); ctx.set_source_rgb(*RED)
            centered(ctx, scene["sub"], cx, H / 2 + 150 * u + len(lines) * size)

    vignette(ctx, W, H)
    grain(surf, 6, idx)
    surf.write_to_png(path)


# ---------------------------------------------------------------- audio / captions
def ass_header(W, H, vertical):
    size = 112 if vertical else 84
    margin_v = int(H * 0.20) if vertical else 70
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Oswald,{size},&H00F4F4F4,&H00FFFFFF,&H00101010,&H80000000,1,0,0,0,100,100,1,0,1,4.5,2,2,{int(W*0.08)},{int(W*0.08)},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ts(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def caption_chunks(sentence, maxw=6):
    words = sentence.split()
    n = max(1, math.ceil(len(words) / maxw))
    size = math.ceil(len(words) / n)
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size)]


def build_scene_audio(text, maxw=6, lead=0.35, gap=0.28, tail=0.6):
    """Returns (audio, [(start, end, caption)], duration)."""
    pieces, caps = [np.zeros(int(lead * SR), np.float32)], []
    t = lead
    for s in sentences(text):
        a = tts(s)
        d = len(a) / SR
        chunks = caption_chunks(s, maxw)
        wsum = sum(len(c) for c in chunks)
        ct = t
        for c in chunks:
            cd = d * len(c) / wsum
            caps.append((ct, ct + cd, c)); ct += cd
        pieces += [a, np.zeros(int(gap * SR), np.float32)]
        t += d + gap
    pieces.append(np.zeros(int(tail * SR), np.float32))
    audio = np.concatenate(pieces)
    return audio, caps, len(audio) / SR


# ---------------------------------------------------------------- video
def render_video(scenes, W, H, meta, work, out_path, label):
    vertical = H > W
    os.makedirs(work, exist_ok=True)
    seg_list = []
    all_audio = []
    for i, sc in enumerate(scenes):
        audio, caps, dur = build_scene_audio(sc["narration"], 4 if vertical else 6)
        all_audio.append(audio)
        img = f"{work}/{label}_s{i:03d}.png"
        draw_scene(sc, int(W * PAN), int(H * PAN), i, meta, img)
        ass = f"{work}/{label}_s{i:03d}.ass"
        with open(ass, "w") as f:
            f.write(ass_header(W, H, vertical))
            for a, b, c in caps:
                c = c.replace("{", "(").replace("}", ")")
                f.write(f"Dialogue: 0,{ts(a)},{ts(b)},Cap,,0,0,0,,{c}\n")
        # alternate pan direction per scene; crop window glides across the oversized image
        mx, my = int(W * PAN) - W, int(H * PAN) - H
        dirx = 1 if i % 2 == 0 else -1
        xexpr = f"{mx/2:.1f}+{dirx}*{mx/2:.1f}*(t/{dur:.3f}-0.5)"
        yexpr = f"{my/2:.1f}+{(-1)**(i//2)}*{my/3:.1f}*(t/{dur:.3f}-0.5)"
        seg = f"{work}/{label}_s{i:03d}.mp4"
        fade_out = max(0.0, dur - 0.35)
        pic_fx, dust_a = fx.scene_fx(sc.get("type", "card"))
        dust = fx.dust_loop(W, H)
        fc = (f"[0:v]crop={W}:{H}:x='{xexpr}':y='{yexpr}',{pic_fx},format=gbrp[b];"
              f"[1:v]format=gbrp[d];"
              f"[b][d]blend=all_mode=screen:all_opacity={dust_a}[m];"
              f"[m]fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out:.3f}:d=0.35,ass={ass},format=yuv420p[v]")
        run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS), "-i", img,
             "-stream_loop", "-1", "-i", dust,
             "-t", f"{dur:.3f}", "-filter_complex", fc, "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "27" if not vertical else "25", "-r", str(FPS), "-an", seg])
        seg_list.append(seg)
        print(f"  [{label}] scene {i+1}/{len(scenes)} {dur:.1f}s", flush=True)

    narration = np.concatenate(all_audio)
    total = len(narration) / SR
    sf.write(f"{work}/{label}_narration_raw.wav", narration, SR)
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{work}/{label}_narration_raw.wav",
         "-af", VOICE_FX, "-ar", str(SR), f"{work}/{label}_narration.wav"])
    # mystery music bed (procedural, royalty-free) — seed varies per episode
    seed = int(str(meta.get("number", "0")).lstrip("0") or 0)
    sf.write(f"{work}/{label}_music.wav", music.make(total + 1, seed), SR)
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{work}/{label}_music.wav",
         "-af", "aecho=0.8:0.7:120|260:0.25|0.18,volume=0.11,afade=t=in:d=3", f"{work}/{label}_bed.wav"])
    with open(f"{work}/{label}_list.txt", "w") as f:
        for s in seg_list:
            f.write(f"file '{os.path.abspath(s)}'\n")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{work}/{label}_list.txt",
         "-i", f"{work}/{label}_narration.wav", "-i", f"{work}/{label}_bed.wav",
         "-filter_complex", "[1:a][2:a]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=11[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
         "-movflags", "+faststart", out_path])
    size_mb = os.path.getsize(out_path) / 1e6
    print(f"  [{label}] done {total:.1f}s {size_mb:.1f}MB", flush=True)
    if size_mb > 95:
        tmp = out_path + ".tmp.mp4"
        br = int(85e6 * 8 / total / 1000) - 140
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", out_path, "-c:v", "libx264", "-preset", "veryfast",
             "-b:v", f"{br}k", "-maxrate", f"{br}k", "-bufsize", f"{2*br}k", "-c:a", "copy",
             "-movflags", "+faststart", tmp])
        os.replace(tmp, out_path)
        print(f"  [{label}] recompressed to {os.path.getsize(out_path)/1e6:.1f}MB", flush=True)
    return total


def render_thumb(ep, out):
    W, H = 1280, 720
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    background(ctx, W, H, 99)
    text = (ep.get("thumbnail_text") or ep["title"]).upper()
    size, lines = fit_lines(ctx, "Bebas Neue", text, W * 0.86, H * 0.62, 170, 70, 0.95)
    ctx.set_source_rgb(*INK)
    y = H * 0.20 + size * 0.85
    for i, l in enumerate(lines):
        ctx.move_to(70, y + i * size * 0.95); ctx.show_text(l)
    stamp(ctx, W - 250, H - 120, "UNSEALED", 90, -0.14)
    font(ctx, "Special Elite", 30); ctx.set_source_rgb(*RED)
    ctx.move_to(72, 70); ctx.show_text(f"CASE FILE No. {ep.get('number', '001')}")
    vignette(ctx, W, H)
    surf.write_to_png(out + ".png")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", out + ".png", "-q:v", "3", out])
    os.remove(out + ".png")


def main():
    ep_path, outdir = sys.argv[1], sys.argv[2]
    only = sys.argv[4] if len(sys.argv) > 4 and sys.argv[3] == "--only" else None
    ep = json.load(open(ep_path))
    os.makedirs(outdir, exist_ok=True)
    work = os.path.join(outdir, "work")
    meta = {"number": ep.get("number", "001")}
    if only in (None, "long"):
        render_video(ep["scenes"], 1920, 1080, meta, work, os.path.join(outdir, "long.mp4"), "long")
        render_thumb(ep, os.path.join(outdir, "thumb.jpg"))
    if ep.get("short") and only in (None, "short"):
        d = render_video(ep["short"]["scenes"], 1080, 1920, meta, work, os.path.join(outdir, "short.mp4"), "short")
        if d > 59:
            print(f"WARNING: short is {d:.1f}s (>59s) — trim the short narration", flush=True)
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
