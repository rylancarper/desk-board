#!/usr/bin/env python3
"""Draws the desk board (weather and one ranked to-do list) as a grayscale PNG.

  python3 build.py                 live weather, output in site/
  python3 build.py --sample        sample weather, for previews without a network
"""
import argparse, json, math, urllib.request
from datetime import datetime, date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
TZ = ZoneInfo("America/New_York")
LAT, LON = 36.0014, -78.9382            # Duke West Campus
W, H = 1072, 1240                       # Paperwhite 3 width; height leaves room for the browser bar
M = 44
INK, SOFT = 0, 85

def font(name, size): return ImageFont.truetype(str(ROOT / "fonts" / f"{name}.ttf"), size)

# ---------- time and text ----------
def clock(t): return f"{t.hour % 12 or 12}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"
def hour(t): return f"{t.hour % 12 or 12} {'AM' if t.hour < 12 else 'PM'}"

def day_label(d, today):
    n = (d - today).days
    if n < 0: return "Overdue"
    if n == 0: return "Today"
    if n == 1: return "Tomorrow"
    if n < 7: return d.strftime("%A")
    return f"{d.strftime('%a, %b')} {d.day}"

def wrap(dr, text, f, width, lines=2):
    out, line = [], ""
    for w in text.split():
        t = f"{line} {w}".strip()
        if dr.textlength(t, font=f) <= width or not line: line = t
        else: out.append(line); line = w
    out.append(line)
    if len(out) > lines:
        out = out[:lines]
        while dr.textlength(out[-1] + "…", font=f) > width: out[-1] = out[-1][:-1].rstrip()
        out[-1] += "…"
    return out

# ---------- weather ----------
WORDS = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Cloudy", 45: "Fog", 48: "Fog",
         51: "Drizzle", 53: "Drizzle", 55: "Drizzle", 56: "Icy drizzle", 57: "Icy drizzle",
         61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain", 67: "Freezing rain",
         71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow", 80: "Showers", 81: "Showers",
         82: "Heavy showers", 85: "Snow showers", 86: "Snow showers", 95: "Storms", 96: "Storms", 99: "Storms"}

def live_weather(now):
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
           "&current=temperature_2m,weather_code,is_day&hourly=temperature_2m,weather_code,precipitation_probability"
           "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max"
           "&temperature_unit=fahrenheit&timezone=America%2FNew_York&forecast_days=2")
    with urllib.request.urlopen(url, timeout=30) as r: j = json.load(r)
    h, d = j["hourly"], j["daily"]
    idx = {t: i for i, t in enumerate(h["time"])}
    slots = []
    for step in (3, 6, 9):
        t = (now + timedelta(hours=step)).replace(minute=0)
        i = idx.get(t.strftime("%Y-%m-%dT%H:00"))
        if i is not None:
            slots.append([hour(t), h["temperature_2m"][i], h["weather_code"][i], h["precipitation_probability"][i]])
    return {"current": j["current"], "hourly": slots, "high": d["temperature_2m_max"][0],
            "low": d["temperature_2m_min"][0], "rain": d["precipitation_probability_max"][0]}

def icon(code, size, day=True):
    S = size * 4; im = Image.new("L", (S, S), 255); d = ImageDraw.Draw(im); u = S / 100
    lw = max(4, round(5.5 * u))
    def sun(cx, cy, r, skip=()):
        d.ellipse([(cx-r)*u, (cy-r)*u, (cx+r)*u, (cy+r)*u], outline=INK, width=lw)
        for k in range(8):
            if k in skip: continue
            a = math.pi * k / 4
            p = [((cx+math.cos(a)*q)*u, (cy+math.sin(a)*q)*u) for q in (r+7, r+16)]
            d.line(p, fill=INK, width=lw)
    def moon(cx, cy, r):
        d.ellipse([(cx-r)*u, (cy-r)*u, (cx+r)*u, (cy+r)*u], fill=INK)
        d.ellipse([(cx-r*.35)*u, (cy-r*1.15)*u, (cx+r*1.45)*u, (cy+r*.65)*u], fill=255)
    def cloud(dy=0):
        parts = [(14, 48, 46, 80), (30, 30, 70, 72), (56, 44, 90, 80)]
        for g, c in ((0, INK), (5.5, 255)):
            for x0, y0, x1, y1 in parts:
                d.ellipse([(x0+g)*u, (y0+g+dy)*u, (x1-g)*u, (y1-g+dy)*u], fill=c)
            d.rectangle([(30)*u, (58+dy)*u, (73)*u, (80-g+dy)*u], fill=c)
    body = (lambda x, y, r: sun(x, y, r, (1, 2, 3, 4) if r < 20 else ())) if day else (lambda x, y, r: moon(x, y, r + 6))
    if code in (0, 1): body(50, 50, 22) if day else moon(50, 50, 34)
    elif code == 2: body(66, 34, 15); cloud(6)
    elif code in (3,): cloud(-4)
    elif code in (45, 48):
        cloud(-16)
        for y in (76, 88): d.line([(20*u, y*u), (82*u, y*u)], fill=INK, width=lw)
    else:
        cloud(-18)
        snow = code in (71, 73, 75, 77, 85, 86)
        if code >= 95:
            d.polygon([(54*u, 62*u), (38*u, 82*u), (50*u, 82*u), (44*u, 99*u), (64*u, 76*u), (52*u, 76*u)], fill=INK)
        else:
            for x in (32, 51, 70):
                if snow: d.ellipse([(x-4)*u, 76*u, (x+4)*u, 84*u], fill=INK)
                else: d.line([(x*u, 72*u), ((x-7)*u, 90*u)], fill=INK, width=lw)
    return im.resize((size, size), Image.LANCZOS)

# ---------- drawing ----------
def draw(board, wx, now):
    im = Image.new("L", (W, H), 255); d = ImageDraw.Draw(im); today = now.date()
    put = lambda x, y, t, f, size, fill=INK, anchor="la": d.text((x, y), t, font=font(f, size), fill=fill, anchor=anchor)
    R, bottom = W - M, H - 64
    put(M, 34, f"{now.strftime('%A, %B')} {now.day}", "Bold", 62)
    d.line([(M, 136), (R, 136)], fill=INK, width=4)

    # weather: now on the left, the next hours on the right
    if wx:
        c = wx["current"]; code = c["weather_code"]
        temp = f"{round(c['temperature_2m'])}°"; tw = round(d.textlength(temp, font=font("Bold", 244)))
        put(M - 5, 366, temp, "Bold", 244, anchor="ls")
        x = M + tw + 22; size = min(214, 712 - x)       # a three-digit day gets a smaller icon
        im.paste(icon(code, size, bool(c["is_day"])), (x, 372 - round(size * .92)))
        put(M, 404, WORDS.get(code, ""), "SemiBold", 62)
        put(M, 482, f"High {round(wx['high'])}°, low {round(wx['low'])}°, rain {round(wx['rain'])}%", "Regular", 44, SOFT)
        for i, (lab, t, hc, _) in enumerate(wx["hourly"]):
            y = 222 + 124 * i; h24 = int(lab.split()[0]) % 12 + (12 if lab.endswith("PM") else 0)
            put(732, y, lab, "Regular", 40, SOFT, "lm")
            im.paste(icon(hc, 74, 7 <= h24 < 18), (860, y - 38))
            put(R, y, f"{round(t)}°", "SemiBold", 58, anchor="rm")
    else:
        put(M, 210, "Couldn't load the weather.", "Regular", 52)
    d.line([(M, 572), (R, 572)], fill=INK, width=4)

    # one list, already in the order it should be done
    put(M, 596, "To do", "SemiBold", 42, SOFT)
    items, y, step = board.get("todo", []), 662, 98
    if not items: put(M, y + 10, "All clear.", "Regular", 60)
    room = (bottom - y) // step
    for it in items[:room]:
        when = day_label(date.fromisoformat(it["due"]), today) if it.get("due") else ""
        mid = y + step // 2
        d.rounded_rectangle([M, mid - 23, M + 46, mid + 23], radius=8, outline=INK, width=5)
        wf = font("Regular", 40); ww = d.textlength(when, font=wf)
        tf = font("SemiBold", 58); x = M + 72
        d.text((x, mid), wrap(d, it["text"], tf, R - ww - 28 - x, 1)[0], font=tf, fill=INK, anchor="lm")
        put(R, mid, when, "Bold" if when == "Overdue" else "Regular", 40, INK if when == "Overdue" else SOFT, "rm")
        y += step

    # footer: says plainly when either half is old
    up = datetime.fromisoformat(board["updated"]).astimezone(TZ)
    lists = clock(up) if up.date() == today else f"{up.strftime('%a, %b')} {up.day}"
    put(M, bottom + 14, f"Weather {clock(now)}" if wx else f"Last try {clock(now)}", "Regular", 30, SOFT)
    put(R, bottom + 14, f"List updated {lists}", "Regular", 30, SOFT, "ra")
    return im

PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Desk board</title>
<meta name="robots" content="noindex,nofollow">
<meta http-equiv="refresh" content="1800">
<style>html,body{margin:0;padding:0;background:#fff}img{display:block;border:0}</style></head>
<body><img id="b" src="board.png?%s" width="%d" height="%d" alt="Desk board"></body></html>
"""

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true"); ap.add_argument("--now"); ap.add_argument("--board", default=str(ROOT / "board.json"))
    ap.add_argument("--no-weather", action="store_true"); ap.add_argument("--out", default=str(ROOT / "site"))
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now).replace(tzinfo=TZ) if a.now else datetime.now(TZ)
    board = json.loads(Path(a.board).read_text())
    try: wx = None if a.no_weather else json.loads((ROOT / "sample_weather.json").read_text()) if a.sample else live_weather(now)
    except Exception as e: print("weather failed:", e); wx = None
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    img = draw(board, wx, now)
    img.quantize(16, dither=Image.Dither.NONE).convert("L").save(out / "board.png", optimize=True)
    (out / "index.html").write_text(PAGE % (now.strftime("%Y%m%d%H%M"), W, H))
    print("wrote", out / "board.png", (out / "board.png").stat().st_size // 1024, "KB")
