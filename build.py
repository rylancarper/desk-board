#!/usr/bin/env python3
"""Draws the desk board (weather, today, outstanding, coming up) as a grayscale PNG.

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
M, PAD = 44, 36
INK, SOFT, RULE = 0, 85, 150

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
def heading(d, x, y, text): d.text((x, y), text, font=font("SemiBold", 34), fill=SOFT)

def fit_rows(d, items, f, width, bottom, y, draw_row, height_of):
    """Draws rows until space runs out, then says how many are left."""
    for i, it in enumerate(items):
        left = len(items) - i
        need = height_of(it) + (44 if left > 1 else 0)
        if y + need > bottom:
            d.text((d_x[0], y), f"+{left} more", font=font("Regular", 34), fill=SOFT); return
        y = draw_row(it, y)

d_x = [0]

def draw(board, wx, now, big=False):
    k = 1.26 if big else 1
    q = lambda v: round(v * k)
    im = Image.new("L", (W, H), 255); d = ImageDraw.Draw(im); today = now.date()
    d.text((M, 34), f"{now.strftime('%A, %B')} {now.day}", font=font("Bold", 60), fill=INK)
    top, midx, midy = 136, W // 2, 136 + (H - 136 - 70) // 2
    bottom = H - 70
    d.line([(M, top), (W - M, top)], fill=INK, width=4)
    d.line([(M, midy), (W - M, midy)], fill=RULE, width=2)
    d.line([(midx, top + 28), (midx, bottom - 8)], fill=RULE, width=2)
    colw = midx - M - PAD
    L, R = M, midx + PAD

    # weather
    y = top + 28; heading(d, L, y, "Weather")
    if wx:
        c = wx["current"]
        im.paste(icon(c["weather_code"], 176, bool(c["is_day"])), (midx - PAD - 176, y + 48))
        d.text((L - 2, y + 34), f"{round(c['temperature_2m'])}°", font=font("Bold", 168), fill=INK)
        d.text((L, y + 234), WORDS.get(c["weather_code"], ""), font=font("SemiBold", 48 if big else 42), fill=INK)
        d.text((L, y + 288), f"High {round(wx['high'])}°, low {round(wx['low'])}°, rain {round(wx['rain'])}%",
               font=font("Regular", 37 if big else 34), fill=SOFT)
        n = max(1, len(wx["hourly"])); cw = colw / 3
        for i, (lab, t, code, _) in enumerate(wx["hourly"]):
            x = L + cw * i; day = 7 <= (int(lab.split()[0]) % 12 + (12 if lab.endswith("PM") else 0)) < 18
            d.text((x, y + 368), lab, font=font("Regular", 36 if big else 32), fill=SOFT)
            d.text((x, y + 404), f"{round(t)}°", font=font("SemiBold", 50 if big else 46), fill=INK)
            im.paste(icon(code, 58, day), (int(x + (84 if big else 78)), y + 402))
    else:
        d.text((L, y + 70), "Couldn't load", font=font("Regular", 40), fill=INK)
        d.text((L, y + 118), "the weather.", font=font("Regular", 40), fill=INK)

    f_item, f_sub = font("SemiBold", q(38)), font("Regular", q(32) - (2 if big else 0))

    def checklist(x, y, title, items, bottom, empty):
        heading(d, x, y, title); y += 64; d_x[0] = x
        if not items: d.text((x, y), empty, font=font("Regular", 40), fill=INK); return
        tx, tw = x + q(48), colw - q(48)
        def parts(it):
            it = {"text": it} if isinstance(it, str) else it
            return wrap(d, it["text"], f_item, tw), (day_label(date.fromisoformat(it["due"]), today) if it.get("due") else None)
        def hgt(it): ls, s = parts(it); return q(46) * len(ls) + (q(38) if s else 0)
        def row(it, y):
            ls, s = parts(it)
            d.rounded_rectangle([x, y + q(6), x + q(31), y + q(37)], radius=6, outline=INK, width=4)
            for l in ls: d.text((tx, y), l, font=f_item, fill=INK); y += q(46)
            if s: d.text((tx, y), s, font=f_sub, fill=INK if s == "Overdue" else SOFT); y += q(38)
            return y + 20
        fit_rows(d, items, f_item, tw, bottom, y, row, hgt)

    checklist(R, top + 28, "Today", board.get("today", []), midy - 12, "All clear.")
    order = sorted(board.get("outstanding", []), key=lambda i: i.get("due") or "9999")
    checklist(L, midy + 28, "Outstanding", order, bottom, "Nothing waiting.")

    # coming up
    y = midy + 28; heading(d, R, y, "Coming up"); y += 64; d_x[0] = R
    ev = sorted((e for e in board.get("upcoming", []) if datetime.fromisoformat(e["at"]).replace(tzinfo=TZ) >= now),
                key=lambda e: e["at"])
    if not ev: d.text((R, y), "Nothing scheduled.", font=font("Regular", 40), fill=INK)
    def e_h(e): return q(38) + q(46) * len(wrap(d, e["text"], f_item, colw))
    def e_row(e, y):
        t = datetime.fromisoformat(e["at"])
        d.text((R, y), f"{day_label(t.date(), today)}, {clock(t)}", font=f_sub, fill=SOFT); y += q(38)
        for l in wrap(d, e["text"], f_item, colw): d.text((R, y), l, font=f_item, fill=INK); y += q(46)
        return y + 24
    fit_rows(d, ev, f_item, colw, bottom, y, e_row, e_h)

    # footer: says plainly when either half is old
    up = datetime.fromisoformat(board["updated"]).astimezone(TZ)
    lists = clock(up) if up.date() == today else f"{up.strftime('%a, %b')} {up.day}"
    d.line([(M, bottom + 4), (W - M, bottom + 4)], fill=RULE, width=2)
    d.text((M, bottom + 18), (f"Weather {clock(now)}" if wx else f"Last try {clock(now)}"), font=font("Regular", 28), fill=SOFT)
    s = f"Lists updated {lists}"; f = font("Regular", 28)
    d.text((W - M - d.textlength(s, font=f), bottom + 18), s, font=f, fill=SOFT)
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
    ap.add_argument("--sample", action="store_true"); ap.add_argument("--big", action="store_true"); ap.add_argument("--now"); ap.add_argument("--board", default=str(ROOT / "board.json"))
    ap.add_argument("--no-weather", action="store_true"); ap.add_argument("--out", default=str(ROOT / "site"))
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now).replace(tzinfo=TZ) if a.now else datetime.now(TZ)
    board = json.loads(Path(a.board).read_text())
    try: wx = None if a.no_weather else json.loads((ROOT / "sample_weather.json").read_text()) if a.sample else live_weather(now)
    except Exception as e: print("weather failed:", e); wx = None
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    img = draw(board, wx, now, a.big)
    img.quantize(16, dither=Image.Dither.NONE).convert("L").save(out / "board.png", optimize=True)
    (out / "index.html").write_text(PAGE % (now.strftime("%Y%m%d%H%M"), W, H))
    print("wrote", out / "board.png", (out / "board.png").stat().st_size // 1024, "KB")
