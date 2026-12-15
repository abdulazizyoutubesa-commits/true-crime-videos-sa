"""Light background effects: a looping dust layer + per-scene-type light filters."""
import os, subprocess, random, math
import cairocffi as cairo

CACHE = os.path.expanduser("~/.cache/cfu")


def dust_loop(W, H, secs=8, fps=30):
    """Slow floating dust motes on black, loopable; blended with 'screen' so black = no change."""
    path = f"{CACHE}/dust_{W}x{H}.mp4"
    if os.path.exists(path):
        return path
    os.makedirs(CACHE, exist_ok=True)
    rng = random.Random(7)
    u = min(W, H) / 1080
    motes = [dict(x=rng.uniform(0, W), y=rng.uniform(0, H), r=rng.uniform(1.2, 4.5) * u,
                  a=rng.uniform(0.15, 0.55), ax=rng.uniform(10, 45) * u, ay=rng.uniform(8, 30) * u,
                  ph=rng.uniform(0, 6.28), k=rng.choice([1, 2])) for _ in range(int(70 * W * H / 1920 / 1080) + 20)]
    n = secs * fps
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
                          "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "20", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    for f in range(n):
        ctx.set_source_rgb(0, 0, 0); ctx.paint()
        t = 2 * math.pi * f / n            # one full cycle per loop -> seamless
        for m in motes:
            x = m["x"] + m["ax"] * math.sin(m["k"] * t + m["ph"])
            y = m["y"] + m["ay"] * math.cos(t + m["ph"])
            tw = 0.6 + 0.4 * math.sin(2 * t + m["ph"] * 3)
            g = cairo.RadialGradient(x, y, 0, x, y, m["r"] * 2.2)
            g.add_color_stop_rgba(0, 1, 0.97, 0.9, m["a"] * tw)
            g.add_color_stop_rgba(1, 1, 0.97, 0.9, 0)
            ctx.set_source(g); ctx.arc(x, y, m["r"] * 2.2, 0, 6.29); ctx.fill()
        surf.flush()
        p.stdin.write(bytes(surf.get_data()))
    p.stdin.close(); p.wait()
    return path


# per scene type: (extra filter on the picture, dust opacity)
def scene_fx(kind):
    flick = "eq=brightness='{}':eval=frame"
    if kind == "title":      # old-film flicker
        return flick.format("0.022*sin(2*PI*t*1.7)+0.014*sin(2*PI*t*3.1)"), 0.45
    if kind == "date":       # a bulb that dips now and then
        return flick.format("-0.05*gt(sin(2*PI*t*0.37)*sin(2*PI*t*2.9)\\,0.8)+0.01*sin(2*PI*t*0.8)"), 0.5
    if kind in ("name", "end"):   # slowly breathing spotlight
        return "vignette=angle='PI/3.4+0.07*sin(2*PI*t/5)':eval=frame", 0.35
    return flick.format("0.012*sin(2*PI*t*0.5)"), 0.55   # paper cards: dust drifting over the file
