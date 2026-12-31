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
# Paperwhite 3 screen: 1072 x 1448. The browser bar leaves about 1072 x 1231 for the page.
# The browser can't rotate, so the board is drawn wide and then turned to fit the upright screen.
W, H = 1280, 1072                      # the space beside the browser bar, measured from photos of the real Kindle
TURN = 90                               # 90: charging port on the left. 270: port on the right.
M = 44
INK, SOFT, RULE = 0, 0, 60             # grays wash out on the real screen, so small text is black too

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
# The stand hides about 7 mm of screen at the charging end, so the words stay clear of it. Pictures still fill the page.
LEFT, RIGHT = (M + 52, M) if TURN == 90 else (M, M + 52)

def draw(board, wx, now):
    """The board as you read it, with the Kindle on its side."""
    im = Image.new("L", (W, H), 255); d = ImageDraw.Draw(im); today = now.date()
    put = lambda x, y, t, f, size, fill=INK, anchor="la": d.text((x, y), t, font=font(f, size), fill=fill, anchor=anchor)
    R, top, bottom, mid = W - RIGHT, 132, H - 62, LEFT + 510
    put(LEFT, 32, f"{now.strftime('%A, %B')} {now.day}", "Bold", 62)
    d.rounded_rectangle([R - 186, 36, R, 108], radius=36, outline=INK, width=4)
    put(R - 93, 72, "Sleep", "SemiBold", 42, anchor="mm")
    d.line([(LEFT, top), (R, top)], fill=INK, width=4)
    d.line([(mid, top + 34), (mid, bottom - 14)], fill=RULE, width=3)

    # left: weather
    WR = mid - 34
    if wx:
        c = wx["current"]; code = c["weather_code"]
        temp = f"{round(c['temperature_2m'])}°"; tw = round(d.textlength(temp, font=font("Bold", 214)))
        put(LEFT - 4, 344, temp, "Bold", 214, anchor="ls")
        x = LEFT + tw + 6; size = min(168, WR - x)
        if size >= 60: im.paste(icon(code, size, bool(c["is_day"])), (WR - size, 350 - round(size * .94)))
        put(LEFT, 384, WORDS.get(code, ""), "SemiBold", 58)
        put(LEFT, 462, f"High {round(wx['high'])}°, low {round(wx['low'])}°", "Regular", 47, SOFT)
        put(LEFT, 522, f"Rain {round(wx['rain'])}%", "Regular", 47, SOFT)
        col = (WR - LEFT) / 3
        for i, (lab, t, hc, _) in enumerate(wx["hourly"]):
            x = round(LEFT + col * i); h24 = int(lab.split()[0]) % 12 + (12 if lab.endswith("PM") else 0)
            put(x, 664, lab, "Regular", 45, SOFT)
            im.paste(icon(hc, 104, 7 <= h24 < 18), (x - 4, 730))
            put(x, 852, f"{round(t)}°", "SemiBold", 60)
    else:
        put(LEFT, 190, "Couldn't load", "Regular", 52); put(LEFT, 252, "the weather.", "Regular", 52)

    # right, top: the to-do list, already in the order it should be done
    L = mid + 34; y = top + 28; split = 682
    events = sorted((e for e in board.get("events", []) if datetime.fromisoformat(e["at"]).replace(tzinfo=TZ) >= now),
                    key=lambda e: e["at"])
    floor = split - 20 if events else bottom
    put(L, y, "To do", "SemiBold", 42, SOFT); y += 66
    # Only a "hard" deadline can be overdue. Other dates are just when to do it, so they drop off once they pass.
    items = [i for i in board.get("todo", []) if not i.get("until") or date.fromisoformat(i["until"]) >= today]
    if not items: put(L, y, "All clear.", "Regular", 60)
    tf, x = font("SemiBold", 54), L + 66
    for it in items:
        lines = wrap(d, it["text"], tf, R - x)
        when = day_label(date.fromisoformat(it["due"]), today) if it.get("due") else ""
        if when == "Overdue" and not it.get("hard"): when = ""
        if y + 60 * len(lines) + (48 if when else 0) > floor: break
        d.rounded_rectangle([L, y + 10, L + 44, y + 54], radius=8, outline=INK, width=5)
        for l in lines: d.text((x, y), l, font=tf, fill=INK); y += 60
        late = when == "Overdue"
        if when: put(x, y, when, "Bold" if late else "Regular", 44, INK if late else SOFT); y += 48
        y += 20

    # right, bottom: the next thing on the calendar, then the one after it
    if events:
        at = lambda e: datetime.fromisoformat(e["at"])
        d.line([(L, split), (R, split)], fill=RULE, width=3)
        put(L, split + 24, "Next up", "SemiBold", 42, SOFT)
        y = split + 84
        for l in wrap(d, events[0]["text"], font("SemiBold", 62), R - L): put(L, y, l, "SemiBold", 62); y += 68
        put(L, y + 4, f"{day_label(at(events[0]).date(), today)}, {clock(at(events[0]))}", "Regular", 48)
        if len(events) > 1 and y + 116 < bottom:
            n = at(events[1]); near = (n.date() - today).days < 7
            t = f"Then: {events[1]['text']}, {n.strftime('%a') if near else n.strftime('%b ') + str(n.day)}"
            put(L, y + 72, wrap(d, t, font("Regular", 45), R - L, 1)[0], "Regular", 45, SOFT)

    # footer: says plainly when either half is old
    up = datetime.fromisoformat(board["updated"]).astimezone(TZ)
    lists = clock(up) if up.date() == today else f"{up.strftime('%a, %b')} {up.day}"
    put(LEFT, bottom + 10, f"Weather {clock(now)}" if wx else f"Last try {clock(now)}", "Regular", 34, SOFT)
    put(R, bottom + 10, f"List updated {lists}", "Regular", 34, SOFT, "ra")
    return im

HEAD = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Desk board</title>
<meta name="robots" content="noindex,nofollow">
%s<style>html,body{margin:0;padding:0;background:#fff}#b{position:relative;overflow:hidden;width:1072px;height:1284px}img{display:block;border:0}a{outline:0;-webkit-tap-highlight-color:rgba(0,0,0,0)}</style></head>
<body><div id="b">"""
# E-ink keeps a faint trace of the last image. Going black, then white, before the new one shows clears most of it.
# Pictures are drawn a little too long, and the page trims them to the exact space there is, so no white edge shows.
FLASH = """</div><script>(function(){var b=document.getElementById("b"),i=document.images[0],d=document.createElement("div"),t=0,h=window.innerHeight;
if(h>1240&&h<=1300)b.style.height=h+"px";
d.style.cssText="position:absolute;left:0;top:0;width:1072px;height:1300px;background:#000";b.appendChild(d);
setTimeout(function(){d.style.background="#fff"},500);
setTimeout(function w(){if(i.complete||t++>20)b.removeChild(d);else setTimeout(w,250)},1000)})()</script>"""
# Plain links, so a tap works even where the Kindle's old browser won't run scripts.
# The script only moves on to the next picture. The board reloads itself, and a picture stays until it's tapped.
# The Kindle's browser reports taps but never a press-and-hold, so the Sleep button has its own link over that corner.
SLEEP = '<a href="off.html" style="position:absolute;%s;width:150px;height:290px"></a>' % ("left:0;top:0" if TURN == 90 else f"right:0;top:{W - 290}px")
# Black gives off far less of the light, and this page never reloads itself. A tap anywhere brings the board back.
OFF = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Desk board</title><meta name="robots" content="noindex,nofollow">
<style>html,body{margin:0;padding:0;background:#000}a{display:block;width:1072px;height:1284px;background:#000;outline:0;-webkit-tap-highlight-color:rgba(0,0,0,0)}</style></head>
<body><a href="./" onclick="location.href='./?'+new Date().getTime();return false"></a></body></html>
"""
BOARD = HEAD % '<meta http-equiv="refresh" content="1800">\n' + """<a href="%s" onclick="return go()"><img src="board.png?%s" width="%d" height="%d" alt="Desk board"></a>""" + SLEEP.replace("%", "%%") + """<script>function go(){var n=%d,k=new Date().getTime()%%n;if(!n)return false;try{var m=parseInt(localStorage.getItem("k"),10);if(m>=0)k=(m+1)%%n;localStorage.setItem("k",k)}catch(e){}
location.href="p"+(1+k)+".html?%s";return false}</script>""" + FLASH.replace("%", "%%") + "</body></html>\n"
PICTURE = HEAD % "" + """<a href="./?%s"><img src="p%d.png?%s" width="%d" height="%d" alt="Picture. Tap for the board."></a>""" + FLASH.replace("%", "%%") + "</body></html>\n"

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
    img = draw(board, wx, now).rotate(TURN, expand=True)
    img.quantize(16, dither=Image.Dither.NONE).convert("L").save(out / "board.png", optimize=True)
    stamp = now.strftime("%Y%m%d%H%M")
    pics = sorted((ROOT / "photos").glob("*.png"))     # already cropped, 1300 wide and in 16 grays
    for n, p in enumerate(pics, 1):
        pic = Image.open(p).rotate(TURN, expand=True); pic.save(out / f"p{n}.png", optimize=True)
        (out / f"p{n}.html").write_text(PICTURE % (stamp, n, stamp, *pic.size))
    (out / "off.html").write_text(OFF)
    first = f"p{1 + now.hour % len(pics)}.html" if pics else "./"
    (out / "index.html").write_text(BOARD % (first, stamp, *img.size, len(pics), stamp))
    print("wrote", out / "board.png", (out / "board.png").stat().st_size // 1024, "KB")
