"""The cartoon of MarketClash's architecture for the report: the tournament, then the held-out scoring.

    uv run python marketclash/doc/report/make_cartoon.py

Writes figures/fig-cartoon.svg, then renders figures/fig-cartoon.png (3200 x 2260) with headless Chrome
if it is installed; set CHROME to its path otherwise. The labels use macOS fonts with generic fallbacks.
"""

import os
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "figures"
MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

INK = "#2b2d42"
HEAD = "font-family=\"'Arial Rounded MT Bold', 'Avenir Next', Arial, sans-serif\""
BODY = "font-family=\"'Avenir Next', 'Helvetica Neue', Arial, sans-serif\""
MONO = 'font-family="Menlo, Monaco, monospace"'

out = []
add = out.append


def text(x, y, s, size=16, fill=INK, anchor="start", font=BODY, weight="normal", extra=""):
    add(
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
        f'font-weight="{weight}" {font} {extra}>{s}</text>'
    )


def person(cx, base, color, head_r=15, w=20, h=29):
    """A bean-shaped person whose body bottom sits at `base`."""
    top = base - h
    add(
        f'<path d="M{cx - w} {base} Q{cx - w - 2} {top + 2} {cx} {top} Q{cx + w + 2} {top + 2} {cx + w} {base} Z" '
        f'fill="{color}" stroke="{INK}" stroke-width="3.5" stroke-linejoin="round"/>'
    )
    hy = top - head_r + 3
    add(f'<circle cx="{cx}" cy="{hy}" r="{head_r}" fill="#ffe8d6" stroke="{INK}" stroke-width="3.5"/>')
    e = head_r / 3
    add(
        f'<circle cx="{cx - e}" cy="{hy - 1}" r="2.2" fill="{INK}"/><circle cx="{cx + e}" cy="{hy - 1}" r="2.2" fill="{INK}"/>'
    )
    add(
        f'<path d="M{cx - e} {hy + e} Q{cx} {hy + 2 * e} {cx + e} {hy + e}" fill="none" stroke="{INK}" '
        f'stroke-width="2.2" stroke-linecap="round"/>'
    )
    return hy


def tiny(cx, base, color):
    add(
        f'<path d="M{cx - 8} {base} Q{cx - 9} {base - 13} {cx} {base - 14} Q{cx + 9} {base - 13} {cx + 8} {base} Z" '
        f'fill="{color}" stroke="{INK}" stroke-width="2"/>'
    )
    add(f'<circle cx="{cx}" cy="{base - 19}" r="6" fill="#ffe8d6" stroke="{INK}" stroke-width="2"/>')


def arrow(d, width=4):
    add(
        f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{width}" stroke-linecap="round" '
        f'stroke-linejoin="round" marker-end="url(#arrow)"/>'
    )


def card_shadow(x, y, w, h, r):
    add(f'<rect x="{x + 6}" y="{y + 6}" width="{w}" height="{h}" rx="{r}" fill="{INK}" opacity="0.13"/>')


W, H = 1600, 1130
add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
add(
    f"""<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="4.5" markerHeight="4.5" orient="auto-start-reverse">
  <path d="M0 0 L10 5 L0 10 z" fill="{INK}"/></marker>
<pattern id="stripes" width="10" height="10" patternUnits="userSpaceOnUse">
  <rect width="5" height="10" fill="{INK}"/><rect x="5" width="5" height="10" fill="#ffffff"/></pattern>
<symbol id="robot" overflow="visible">
  <line x1="0" y1="-58" x2="0" y2="-76" stroke="{INK}" stroke-width="4" stroke-linecap="round"/>
  <circle cx="0" cy="-82" r="8" fill="#ffd166" stroke="{INK}" stroke-width="3"/>
  <rect x="-53" y="-36" width="9" height="22" rx="4" fill="{INK}"/>
  <rect x="44" y="-36" width="9" height="22" rx="4" fill="{INK}"/>
  <rect x="-46" y="-58" width="92" height="68" rx="20" fill="currentColor" stroke="{INK}" stroke-width="4"/>
  <rect x="-33" y="-46" width="66" height="42" rx="13" fill="#ffffff" stroke="{INK}" stroke-width="3"/>
  <circle cx="-13" cy="-27" r="6" fill="{INK}"/><circle cx="13" cy="-27" r="6" fill="{INK}"/>
  <circle cx="-11" cy="-29" r="2" fill="#fff"/><circle cx="15" cy="-29" r="2" fill="#fff"/>
  <path d="M-10 -15 Q0 -8 10 -15" fill="none" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>
  <rect x="-36" y="14" width="72" height="54" rx="16" fill="currentColor" stroke="{INK}" stroke-width="4"/>
  <circle cx="0" cy="34" r="8" fill="#fff" stroke="{INK}" stroke-width="3"/>
</symbol>
</defs>"""
)
add(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')

# Title
text(800, 58, "How MarketClash works", 40, anchor="middle", font=HEAD)
text(
    800,
    94,
    "AI agents improve trading bots in one market; then every version sits an exam "
    "in markets and against opponents it has never seen",
    19,
    fill="#475569",
    anchor="middle",
)

# ---------------------------------------------------------------- Panel 1: training
add(f'<rect x="40" y="140" width="1520" height="520" rx="30" fill="#eaf2ff" stroke="{INK}" stroke-width="4"/>')

# Return arrow: scoreboard -> agents
arrow("M1365 258 V214 Q1365 196 1347 196 H288 Q270 196 270 214 V244")
text(
    820,
    184,
    "next round: logs and scores go back to the agents",
    15,
    fill="#334155",
    anchor="middle",
    extra='font-style="italic"',
)

add(f'<rect x="62" y="116" width="620" height="48" rx="24" fill="#5b8def" stroke="{INK}" stroke-width="4"/>')
text(372, 148, "Step 1 · Training: a CodeClash tournament (15 rounds)", 21, fill="#ffffff", anchor="middle", font=HEAD)

# Agents at a desk
for cx, color in [(170, "#5b8def"), (370, "#f4a259")]:
    add(f'<use href="#robot" x="{cx}" y="330" color="{color}"/>')
    # hands on keyboard
    add(f'<circle cx="{cx - 40}" cy="372" r="9" fill="{color}" stroke="{INK}" stroke-width="3"/>')
    add(f'<circle cx="{cx + 40}" cy="372" r="9" fill="{color}" stroke="{INK}" stroke-width="3"/>')
    # laptop seen from behind
    add(f'<rect x="{cx - 36}" y="336" width="72" height="46" rx="6" fill="#d9dde3" stroke="{INK}" stroke-width="3.5"/>')
    text(cx, 365, "&lt;/&gt;", 15, fill="#64748b", anchor="middle", font=MONO, weight="bold")
add(f'<rect x="80" y="380" width="380" height="24" rx="6" fill="#c08552" stroke="{INK}" stroke-width="4"/>')
for lx in (100, 428):
    add(f'<rect x="{lx}" y="404" width="12" height="38" fill="#a0683e" stroke="{INK}" stroke-width="3"/>')
text(170, 397, "Agent A", 14, fill="#ffffff", anchor="middle", font=HEAD)
text(370, 397, "Agent B", 14, fill="#ffffff", anchor="middle", font=HEAD)
text(270, 478, "Two AI coding agents", 20, anchor="middle", font=HEAD)
text(270, 504, "Each improves its own bot, trader.py.", 16, anchor="middle")
text(270, 526, "Reads last round's logs, edits, tests locally.", 16, anchor="middle")
text(270, 548, "No internet · at most 30 model calls a round.", 16, anchor="middle")

# Agents -> market
arrow("M472 358 H544")
text(507, 344, "bots", 15, anchor="middle", font=HEAD)

# Market building
add(
    f'<polygon points="545,262 860,214 1175,262" fill="#ffe3a3" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>'
)
text(860, 254, "THE MARKET", 21, anchor="middle", font=HEAD, extra='letter-spacing="3"')
add(f'<rect x="560" y="262" width="600" height="316" fill="#fffaf0" stroke="{INK}" stroke-width="4"/>')
add(f'<rect x="545" y="578" width="630" height="14" rx="4" fill="#e9d8a6" stroke="{INK}" stroke-width="3.5"/>')

# Order book board
add(f'<rect x="588" y="282" width="262" height="172" rx="14" fill="#1f2a44" stroke="{INK}" stroke-width="4"/>')
text(719, 308, "ORDER BOOK", 15, fill="#ffffff", anchor="middle", font=HEAD, extra='letter-spacing="1.5"')
rows = [
    (336, "SELL", "100.07", "× 4", "#ff8fa3"),
    (360, "SELL", "100.05", "× 3", "#ff8fa3"),
    (398, "BUY", "99.98", "× 5", "#7ae582"),
    (422, "BUY", "99.95", "× 2", "#7ae582"),
]
for y, side, price, qty, color in rows:
    text(612, y, side, 16, fill=color, font=MONO, weight="bold")
    text(750, y, price, 16, fill=color, anchor="end", font=MONO, weight="bold")
    text(764, y, qty, 16, fill=color, font=MONO)
add('<line x1="608" y1="375" x2="776" y2="375" stroke="#94a3b8" stroke-width="2" stroke-dasharray="5 5"/>')
text(830, 380, "spread", 12, fill="#94a3b8", anchor="end")
text(719, 446, "sellers wait above, buyers below", 12, fill="#cbd5e1", anchor="middle")

# Hidden true value cloud
circles = [(970, 350, 32), (1008, 322, 40), (1055, 330, 34), (1085, 356, 26), (1030, 368, 30), (990, 372, 26)]
for cx, cy, r in circles:
    add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{INK}" stroke="{INK}" stroke-width="8"/>')
for cx, cy, r in circles:
    add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#eef0ff"/>')
add(
    '<polyline points="956,368 970,360 984,366 996,354 1008,360 1020,352 1026,326 1038,332 1052,322 '
    '1066,330 1082,320" fill="none" stroke="#6c63ff" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round"/>'
)
text(984, 336, "?", 34, fill="#6c63ff", anchor="middle", font=HEAD)
text(1025, 424, "hidden true value", 15, anchor="middle", font=HEAD)
text(1025, 444, "random walk + sudden jumps", 13, fill="#475569", anchor="middle")

# Background traders
traders = [
    (620, "#c3aed6", "noise", "×10 · random"),
    (740, "#8ecae6", "market maker", "×2 · quotes both"),
    (860, "#ffb4a2", "momentum", "×3 · follows trends"),
    (980, "#b5e48c", "fundamental", "×5 · noisy value"),
    (1100, "#ffd166", "informed", "×1 · knows value"),
]
for cx, color, name, note in traders:
    hy = person(cx, 527, color)
    text(cx, 551, name, 14, anchor="middle", font=HEAD)
    text(cx, 569, note, 12, fill="#475569", anchor="middle")
# accessories
add(
    f'<g transform="rotate(14 650 505)"><rect x="641" y="496" width="19" height="19" rx="4" fill="#fff" stroke="{INK}" stroke-width="3"/>'
    f'<circle cx="646" cy="501" r="1.8" fill="{INK}"/><circle cx="650.5" cy="505.5" r="1.8" fill="{INK}"/>'
    f'<circle cx="655" cy="510" r="1.8" fill="{INK}"/></g>'
)
for i in range(5):
    add(
        f'<rect x="{714 + i * 10.4}" y="461" width="10.4" height="10" fill="{"#e63946" if i % 2 == 0 else "#ffffff"}"/>'
    )
add(f'<rect x="714" y="461" width="52" height="10" fill="none" stroke="{INK}" stroke-width="3" rx="2"/>')
add(
    '<polyline points="880,522 891,508 900,514 914,494" fill="none" stroke="#e76f51" stroke-width="3.5" '
    'stroke-linecap="round" stroke-linejoin="round"/>'
)
add(
    '<path d="M906 493 L916 491 L914 501" fill="none" stroke="#e76f51" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>'
)
add(f'<line x1="1010" y1="508" x2="1020" y2="520" stroke="{INK}" stroke-width="4.5" stroke-linecap="round"/>')
add(f'<circle cx="1004" cy="500" r="9" fill="#e0f7ff" stroke="{INK}" stroke-width="3"/>')
add(f'<rect x="1115" y="512" width="22" height="7" rx="2" fill="#a0683e" stroke="{INK}" stroke-width="2.5"/>')
add(f'<circle cx="1126" cy="501" r="11" fill="#c7b8ff" stroke="{INK}" stroke-width="3"/>')
add('<circle cx="1122" cy="497" r="3" fill="#ffffff"/>')

text(860, 618, "1 stock · 21 rule-based background traders", 16, anchor="middle", weight="bold")
text(860, 640, "1,000 steps a day · 50 days per round", 16, anchor="middle")

# Referee and scoreboard
add(f'<rect x="1215" y="262" width="300" height="180" rx="16" fill="#1f2a44" stroke="{INK}" stroke-width="4"/>')
text(1365, 294, "ROUND 7", 18, fill="#ffd166", anchor="middle", font=HEAD, extra='letter-spacing="1.5"')
text(1240, 330, "Agent A", 16, fill="#ffffff", font=HEAD)
text(1490, 330, "+$12.40 / day", 16, fill="#ffffff", anchor="end", font=MONO)
text(1240, 362, "Agent B", 16, fill="#ffffff", font=HEAD)
text(1490, 362, "+$8.10 / day", 16, fill="#ffffff", anchor="end", font=MONO)
add('<line x1="1240" y1="380" x2="1490" y2="380" stroke="#475569" stroke-width="2"/>')
text(1365, 414, "Winner: Agent A", 18, fill="#7ae582", anchor="middle", font=HEAD)
add(f'<line x1="1320" y1="506" x2="1346" y2="458" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>')
add('<line x1="1320" y1="506" x2="1346" y2="458" stroke="#ffe8d6" stroke-width="3.5" stroke-linecap="round"/>')
add(
    f'<path d="M1274 562 Q1272 502 1300 500 Q1328 502 1326 562 Z" fill="url(#stripes)" stroke="{INK}" stroke-width="3.5"/>'
)
add(f'<circle cx="1300" cy="482" r="17" fill="#ffe8d6" stroke="{INK}" stroke-width="3.5"/>')
add(f'<circle cx="1294" cy="480" r="2.2" fill="{INK}"/><circle cx="1306" cy="480" r="2.2" fill="{INK}"/>')
add(f'<circle cx="1300" cy="491" r="4" fill="#94a3b8" stroke="{INK}" stroke-width="2"/>')
add(
    f'<path d="M1398 488 H1442 V502 Q1442 524 1420 526 Q1398 524 1398 502 Z" fill="#ffd166" stroke="{INK}" stroke-width="3.5"/>'
)
add(f'<path d="M1398 494 Q1384 496 1388 508 Q1392 516 1400 514" fill="none" stroke="{INK}" stroke-width="3"/>')
add(f'<path d="M1442 494 Q1456 496 1452 508 Q1448 516 1440 514" fill="none" stroke="{INK}" stroke-width="3"/>')
add(f'<rect x="1414" y="526" width="12" height="14" fill="#ffd166" stroke="{INK}" stroke-width="3"/>')
add(f'<rect x="1402" y="540" width="36" height="10" rx="3" fill="#a0683e" stroke="{INK}" stroke-width="3"/>')
text(1365, 618, "Higher average daily profit", 16, anchor="middle", weight="bold")
text(1365, 640, "over 50 days wins the round", 16, anchor="middle")

# ---------------------------------------------------------------- Panel 2: exam
add(f'<rect x="40" y="715" width="1520" height="370" rx="30" fill="#eaf7ef" stroke="{INK}" stroke-width="4"/>')
add(f'<rect x="62" y="691" width="700" height="48" rx="24" fill="#2a9d8f" stroke="{INK}" stroke-width="4"/>')
text(412, 723, "Step 2 · The exam: every saved version is rescored", 21, fill="#ffffff", anchor="middle", font=HEAD)

# Saved versions
labels = ["r0 starter", "r1", "r2", "…", "r15"]
for i, label in enumerate(labels):
    x, y = 82 + i * 30, 770 + i * 26
    add(f'<rect x="{x}" y="{y}" width="150" height="96" rx="10" fill="#ffffff" stroke="{INK}" stroke-width="3"/>')
    text(x + 14, y + 23, label, 15, font=HEAD)
x, y = 202, 874
text(x + 14, y + 48, "trader.py", 14, fill="#64748b", font=MONO)
for j, wbar in enumerate([96, 70, 84]):
    add(f'<rect x="{x + 14}" y="{y + 60 + j * 10}" width="{wbar}" height="5" rx="2.5" fill="#cbd5e1"/>')
text(217, 1005, "Every round's code", 16, anchor="middle", weight="bold")
text(217, 1027, "is saved as a version", 16, anchor="middle", weight="bold")
text(217, 1049, "(r0 is the starter bot)", 14, fill="#475569", anchor="middle")

arrow("M364 870 H390")

# Exam cards
cards = [
    (400, "Home market", ["the training market", "100 fixed days"]),
    (598, "Exam set H", ["13 new markets", "same rules as v2", "new settings"]),
    (796, "Exam set H_v1", ["26 new markets", "same rules as v1", "new settings"]),
    (994, "Sparring panel", ["7 frozen opponents", "hidden from", "the agents"]),
]
for x, title, lines in cards:
    card_shadow(x, 760, 180, 240, 18)
    add(f'<rect x="{x}" y="760" width="180" height="240" rx="18" fill="#ffffff" stroke="{INK}" stroke-width="3.5"/>')
    cx = x + 90
    text(cx, 890, title, 18, anchor="middle", font=HEAD)
    for k, line in enumerate(lines):
        text(cx, 915 + 21 * k, line, 15, fill="#334155", anchor="middle")

# card 1 icon: small market
add(
    f'<polygon points="446,816 490,788 534,816" fill="#ffe3a3" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>'
)
add(f'<rect x="452" y="816" width="76" height="46" fill="#fffaf0" stroke="{INK}" stroke-width="3"/>')
add(f'<rect x="480" y="834" width="20" height="28" rx="3" fill="#c08552" stroke="{INK}" stroke-width="2.5"/>')
add(f'<rect x="460" y="826" width="14" height="12" fill="#bde0fe" stroke="{INK}" stroke-width="2"/>')
add(f'<rect x="506" y="826" width="14" height="12" fill="#bde0fe" stroke="{INK}" stroke-width="2"/>')
# card 2: 13 tiles
blues = ["#8ecae6", "#219ebc", "#a2d2ff", "#bde0fe", "#cdb4db"]
n = 0
for r in range(3):
    for c in range(5):
        if n == 13:
            break
        add(
            f'<rect x="{621 + c * 28}" y="{782 + r * 28}" width="22" height="22" rx="5" fill="{blues[(r * 2 + c) % 5]}" '
            f'stroke="{INK}" stroke-width="2"/>'
        )
        n += 1
# card 3: 26 tiles
greens = ["#b5e48c", "#ffd6a5", "#99d98c", "#fdffb6", "#caffbf", "#ffadad"]
n = 0
for r in range(4):
    for c in range(7):
        if n == 26:
            break
        add(
            f'<rect x="{821.5 + c * 19}" y="{782 + r * 19}" width="15" height="15" rx="3.5" '
            f'fill="{greens[(r * 3 + c) % 6]}" stroke="{INK}" stroke-width="1.8"/>'
        )
        n += 1
# card 4: ice block with 7 figures
add(f'<rect x="1024" y="776" width="120" height="88" rx="14" fill="#d7f3ff" stroke="{INK}" stroke-width="3"/>')
colors = ["#c3aed6", "#8ecae6", "#ffb4a2", "#b5e48c", "#ffd166", "#f4a259", "#5b8def"]
for k, cx in enumerate([1045, 1071, 1097, 1123]):
    tiny(cx, 816, colors[k])
for k, cx in enumerate([1058, 1084, 1110]):
    tiny(cx, 854, colors[4 + k])
add('<path d="M1032 790 L1046 780 M1128 858 L1138 848" stroke="#ffffff" stroke-width="4" stroke-linecap="round"/>')

text(
    787,
    1036,
    "The same 100 days for every version, so differences come only from the code",
    15,
    fill="#334155",
    anchor="middle",
    extra='font-style="italic"',
)

arrow("M1182 870 H1222")

# Report card
add('<g transform="rotate(-2 1384 883)">')
card_shadow(1238, 752, 292, 262, 10)
add(f'<rect x="1238" y="752" width="292" height="262" rx="10" fill="#fffdf5" stroke="{INK}" stroke-width="3.5"/>')
for yy in range(808, 1000, 36):
    add(f'<line x1="1252" y1="{yy + 8}" x2="1516" y2="{yy + 8}" stroke="#dbe7f5" stroke-width="1.5"/>')
add('<line x1="1270" y1="764" x2="1270" y2="1004" stroke="#f4a6a6" stroke-width="1.5"/>')
add(
    '<rect x="1350" y="740" width="70" height="22" rx="3" fill="#ffe3a3" opacity="0.9" transform="rotate(-6 1385 751)"/>'
)
text(1384, 792, "REPORT CARD", 20, anchor="middle", font=HEAD, extra='letter-spacing="2"')
for yy, sym, desc in [
    (836, "Δ_train", "gain at home"),
    (872, "Δ_held", "gain in the exam"),
    (908, "G", "gap: home − exam"),
    (944, "τ", "do rankings agree?"),
]:
    text(1282, yy, sym, 18, font=BODY, weight="bold", fill="#1d4ed8")
    text(1370, yy, desc, 15, fill="#334155")
text(1384, 988, "each compared with the starter bot", 13, fill="#64748b", anchor="middle", extra='font-style="italic"')
add("</g>")
text(1384, 1052, "Did the bot really get better?", 17, anchor="middle", font=HEAD)

text(
    800,
    1114,
    "MarketClash: a market arena for the CodeClash benchmark (Yang et al., 2026)",
    13,
    fill="#64748b",
    anchor="middle",
)
add("</svg>")

svg_path = OUT / "fig-cartoon.svg"
svg_path.write_text("\n".join(out) + "\n")
print(f"wrote {svg_path}")

chrome = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
chrome = chrome or (MAC_CHROME if Path(MAC_CHROME).exists() else None)
if chrome is None:
    print("Chrome not found: set CHROME to render the PNG")
else:
    png_path = OUT / "fig-cartoon.png"
    subprocess.run(
        [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            f"--window-size={W},{H}",
            f"--screenshot={png_path}",
            svg_path.as_uri(),
        ],
        check=True,
        capture_output=True,
    )
    print(f"wrote {png_path}")
