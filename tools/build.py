"""Builds public/index.html from page.tpl.html: draws the studio background and the sign bulbs."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def truss(x0, y0, x1, y1, depth=52, step=46):
    """A lattice beam from (x0,y0) to (x1,y1), drawn as two rails and a zigzag."""
    import math
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    if ny < 0:
        nx, ny = -nx, -ny
    top = f"M{x0:.0f} {y0:.0f} L{x1:.0f} {y1:.0f}"
    bx0, by0, bx1, by1 = x0 + nx * depth, y0 + ny * depth, x1 + nx * depth, y1 + ny * depth
    bot = f"M{bx0:.0f} {by0:.0f} L{bx1:.0f} {by1:.0f}"
    pts = []
    n = int(L // step)
    for i in range(n + 1):
        px, py = x0 + ux * step * i, y0 + uy * step * i
        if i % 2:
            px, py = px + nx * depth, py + ny * depth
        pts.append(f"{px:.0f},{py:.0f}")
    zig = "M" + " L".join(pts)
    return (f'<path d="{top}" stroke-width="5"/><path d="{bot}" stroke-width="5"/>'
            f'<path d="{zig}" stroke-width="2.5"/>')


def lamp(x, y, kind, aim):
    grad = {"w": "lampW", "b": "lampB", "r": "lampR"}[kind]
    cone = (f'<polygon points="{x-14},{y+8} {x+14},{y+8} {x+aim+120},{y+560} {x+aim-120},{y+560}" '
            f'fill="url(#cone{kind})" opacity=".5"/>')
    return (cone +
            f'<rect x="{x-20}" y="{y-26}" width="40" height="30" rx="8" fill="#1a2140" stroke="#3b4a7a" stroke-width="2"/>'
            f'<circle cx="{x}" cy="{y}" r="34" fill="url(#{grad})"/>'
            f'<circle cx="{x}" cy="{y}" r="11" fill="#fff"/>')


def background():
    lamps_l = [(70, 150, "w", 120), (215, 175, "b", 90), (330, 195, "w", 70), (440, 214, "b", 50), (548, 232, "w", 30)]
    lamps_r = [(1920 - x, y, {"w": "w", "b": "b"}[k] if i != 1 else "r", -a) for i, (x, y, k, a) in enumerate(lamps_l)]
    lamps = "".join(lamp(*l) for l in lamps_l + lamps_r)
    beams = (truss(-20, 60, 690, 170) + truss(1940, 60, 1230, 170) +
             truss(-20, 300, 420, 330, depth=30, step=36) + truss(1940, 300, 1500, 330, depth=30, step=36))
    return f'''<svg class="bg" viewBox="0 0 1920 1080" aria-hidden="true">
<defs>
<radialGradient id="gBg" cx="50%" cy="48%" r="72%"><stop offset="0" stop-color="#2448b0"/><stop offset=".5" stop-color="#0f2670"/><stop offset="1" stop-color="#040b2c"/></radialGradient>
<pattern id="dotB" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="10" cy="10" r="3.6" fill="#4b98ff"/></pattern>
<pattern id="dotR" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="10" cy="10" r="3.6" fill="#ff5a45"/></pattern>
<linearGradient id="fL" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity=".75"/><stop offset=".8" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient id="fR" x1="1" x2="0"><stop offset="0" stop-color="#fff" stop-opacity=".75"/><stop offset=".8" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient id="fV" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000"/><stop offset=".15" stop-color="#fff"/><stop offset=".85" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>
<mask id="mL"><rect x="0" y="330" width="460" height="700" fill="url(#fL)"/></mask>
<mask id="mR"><rect x="1460" y="330" width="460" height="700" fill="url(#fR)"/></mask>
<filter id="glow" x="-10%" y="-60%" width="120%" height="220%"><feGaussianBlur stdDeviation="9" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<radialGradient id="lampW"><stop offset="0" stop-color="#fffbe8"/><stop offset=".35" stop-color="#ffd86a"/><stop offset="1" stop-color="#ffb000" stop-opacity="0"/></radialGradient>
<radialGradient id="lampB"><stop offset="0" stop-color="#eefaff"/><stop offset=".35" stop-color="#6fd0ff"/><stop offset="1" stop-color="#1a9cff" stop-opacity="0"/></radialGradient>
<radialGradient id="lampR"><stop offset="0" stop-color="#fff0f0"/><stop offset=".35" stop-color="#ff6a6a"/><stop offset="1" stop-color="#ff2020" stop-opacity="0"/></radialGradient>
<linearGradient id="conew" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe9a0" stop-opacity=".55"/><stop offset="1" stop-color="#ffe9a0" stop-opacity="0"/></linearGradient>
<linearGradient id="coneb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#9edcff" stop-opacity=".55"/><stop offset="1" stop-color="#9edcff" stop-opacity="0"/></linearGradient>
<linearGradient id="coner" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff9a9a" stop-opacity=".55"/><stop offset="1" stop-color="#ff9a9a" stop-opacity="0"/></linearGradient>
<radialGradient id="floor" cx="50%" cy="0%" r="60%"><stop offset="0" stop-color="#3a62d0" stop-opacity=".55"/><stop offset="1" stop-color="#3a62d0" stop-opacity="0"/></radialGradient>
</defs>
<rect width="1920" height="1080" fill="url(#gBg)"/>
<rect x="0" y="330" width="460" height="700" fill="url(#dotB)" mask="url(#mL)"/>
<rect x="1460" y="330" width="460" height="700" fill="url(#dotR)" mask="url(#mR)"/>
<g fill="none" stroke="#5ccbff" stroke-linecap="round" filter="url(#glow)">
<path d="M330 -10 Q960 330 1590 -10" stroke-width="13"/>
<path d="M560 -10 Q960 190 1360 -10" stroke-width="9" opacity=".85"/>
<path d="M-10 262 L600 286" stroke-width="7"/><path d="M1930 262 L1320 286" stroke-width="7"/>
<path d="M-10 940 Q200 905 420 900" stroke-width="5" opacity=".7"/><path d="M1930 940 Q1720 905 1500 900" stroke-width="5" opacity=".7"/>
</g>
<g stroke="#5d6f9f" fill="none" opacity=".8">{beams}</g>
{lamps}
<ellipse cx="960" cy="1000" rx="980" ry="150" fill="url(#floor)"/>
<g fill="none" stroke="#e9b94b">
<ellipse cx="960" cy="985" rx="760" ry="92" stroke-width="5" opacity=".65"/>
<ellipse cx="960" cy="1005" rx="880" ry="118" stroke-width="2.5" opacity=".4"/>
</g>
</svg>'''


def bulbs():
    out = []
    # main sign: left 680, top 92, 560x150, border 9 -> bulbs on the border mid-line
    L, T, W, H = 680 + 4.5, 92 + 4.5, 560 - 9, 150 - 9
    x = L + 30
    while x <= L + W - 30:
        if not (805 - 4 < x < 1115 + 4):
            out.append((x, T))
        out.append((x, T + H))
        x += 27
    y = T + 30
    while y <= T + H - 26:
        out.append((L, y)); out.append((L + W, y))
        y += 27
    # tab: left 805, top 42, 310 wide, down to the sign
    tl, tt, tw = 805 + 4.5, 42 + 4.5, 310 - 9
    x = tl + 26
    while x <= tl + tw - 26:
        out.append((x, tt)); x += 27
    y = tt + 26
    while y <= 92:
        out.append((tl, y)); out.append((tl + tw, y)); y += 27
    a = "".join(f'<i class="bulb" style="left:{x:.0f}px;top:{y:.0f}px"></i>' for i, (x, y) in enumerate(out) if i % 2 == 0)
    b = "".join(f'<i class="bulb" style="left:{x:.0f}px;top:{y:.0f}px"></i>' for i, (x, y) in enumerate(out) if i % 2 == 1)
    return f'<div class="bulbs a">{a}</div><div class="bulbs b">{b}</div>'


tpl = open(os.path.join(HERE, "page.tpl.html"), encoding="utf-8").read()
html = tpl.replace("{{BG}}", '<div class="bg"></div>').replace("{{BULBS}}", bulbs())


def render_bg(path):
    """Draws the studio once into a JPEG, so the TV only has to show a picture."""
    from playwright.sync_api import sync_playwright
    page_html = '<!DOCTYPE html><html><body style="margin:0">' + background().replace('class="bg"', 'width="1920" height="1080"') + '</body></html>'
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.set_content(page_html)
        pg.screenshot(path=path, type="jpeg", quality=86)
        b.close()


render_bg(os.path.join(ROOT, "public", "bg.jpg"))
os.makedirs(os.path.join(ROOT, "public"), exist_ok=True)
open(os.path.join(ROOT, "public", "index.html"), "w", encoding="utf-8").write(html)
print("ok", len(html))
