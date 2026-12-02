#!/usr/bin/env python3
"""Draw the LoadTailQ dispatch pipeline (D1..D4, credit accounting, dispatch stall) as SVG.

Usage: python3 scripts/draw_pipeline.py [out.svg]
"""
import sys
from pathlib import Path

W, H = 1600, 640

# Palette
INK = "#1f2933"
MUTED = "#52606d"
STAGE = "#e4ecf7"
STAGE_EDGE = "#3e6fb0"
NORMAL = "#d3f9d8"
NORMAL_EDGE = "#2b8a3e"
TAIL = "#ffd8d8"
TAIL_EDGE = "#c92a2a"
CNT = "#f3eefc"
CNT_EDGE = "#6b4fb3"
STALL = "#862e9c"
ALU_BUS = "#e67700"
LD_BUS = "#1971c2"
NOTE = "#fff8db"
NOTE_EDGE = "#b08900"
OPT = "#0b7285"

out = []


def rect(x, y, w, h, fill, stroke, rx=8, sw=1.6, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
               f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')


def text(x, y, s, size=14, anchor="start", weight="normal", color=INK, italic=False):
    st = ' font-style="italic"' if italic else ""
    indent = len(s) - len(s.lstrip(" "))  # leading spaces → x offset (SVG collapses them)
    x, s = x + indent * size * 0.3, s.lstrip(" ")
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    out.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
               f'font-weight="{weight}" fill="{color}"{st}>{s}</text>')


def lines(x, y, rows, size=13, gap=18, **kw):
    for i, r in enumerate(rows):
        text(x, y + i * gap, r, size=size, **kw)


def arrow(d, color=INK, sw=1.8, dash=None, marker="ah"):
    ds = f' stroke-dasharray="{dash}"' if dash else ""
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{ds} '
               f'marker-end="url(#{marker}-{color.lstrip("#")})"/>')


def line(d, color=INK, sw=1.8, dash=None):
    ds = f' stroke-dasharray="{dash}"' if dash else ""
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{ds}/>')


def markers(colors):
    defs = ["<defs>"]
    for c in colors:
        defs.append(f'<marker id="ah-{c.lstrip("#")}" viewBox="0 0 10 10" refX="9" refY="5" '
                    f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                    f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>')
    defs.append("</defs>")
    return "\n".join(defs)


# ---------------------------------------------------------------- layout
SY, SH = 85, 175                   # stage boxes: top, height
D1X, D2X, SMW = 178, 264, 36       # D1/D2 (decode): x, width — empty, narrow
SHIFT = 120                        # pipeline part is drawn shifted left by this much
D3X, D3W = 350, 280
D4X, D4W = 670, 300
IQX, IQW = 1010, 360
MID = SY + 87                      # pipeline arrow height

# ---------------------------------------------------------------- title
text(W / 2 + SHIFT, 34, "LoadTailQ — dispatch pipeline & credit accounting", 22, "middle", "bold")

# ---------------------------------------------------------------- stage headers
for x, label in [(D3X, "D3 — Rename"), (D4X, "D4 — Dispatch"),
                 (IQX, "ALU IQ 0 (detailed)"), (1520, "ALU IQ 1 – 5")]:
    text(x, 72, label, 16, weight="bold", color=STAGE_EDGE)
for x, label in [(D1X, "D1"), (D2X, "D2")]:  # narrow stages: centered two-line header
    text(x + SMW / 2, 56, "Decode", 12, "middle", color=STAGE_EDGE)
    text(x + SMW / 2, 74, label, 16, "middle", "bold", STAGE_EDGE)

# ---------------------------------------------------------------- D1 / D2
for x in (D1X, D2X):
    rect(x, SY, SMW, SH, STAGE, STAGE_EDGE)

# ---------------------------------------------------------------- D3
rect(D3X, SY, D3W, SH, STAGE, STAGE_EDGE)
text(D3X + 16, SY + 25, "Rename — conservative reserve", 15, weight="bold")
lines(D3X + 16, SY + 51, [
    "• ReadyOnDispatch eligibility: unknown",
    "• Assume: NOT LoadTailQ-eligible",
    "• dispatch_stall =",
    "  AllocBundleCnt + IssueQNormalOcc > 22",
    "• Else IssueQNormalOcc[q]++ (reserve)",
    "• hold on dispatch_stall",
])

# ---------------------------------------------------------------- D4
rect(D4X, SY, D4W, SH, STAGE, STAGE_EDGE)
text(D4X + 16, SY + 25, "Dispatch — final placement", 15, weight="bold")
lines(D4X + 16, SY + 51, [
    "• Compute ReadyOnDispatch",
    "  (rename: ATAG → VFB/ZLC eligibility)",
    "• Eligible = every src is ROD or load-produced",
    "• Eligible & LoadTailQ free → LoadTailQ",
    "• On LoadTailQ dispatch:",
    "  IssueQNormalOcc[q]--, LoadTailCnt[q]++",
])

for x0, x1 in [(D1X + SMW, D2X), (D2X + SMW, D3X), (D3X + D3W, D4X)]:
    arrow(f"M{x0},{MID} L{x1 - 2},{MID}", STAGE_EDGE, 2.2)

# ---------------------------------------------------------------- counters
CX, CY, CW, CH = 520, 340, 340, 110
rect(CX, CY, CW, CH, "#ffffff", CNT_EDGE, rx=8, sw=2)  # unfilled: state, not a pipe stage
text(CX + 12, CY + 19, "Per-IQ occupancy counters", 13, weight="bold", color=CNT_EDGE)


def flop(x, y, w, h, fill, stroke, label):
    """One flip-flop counter register: square cell with a clock triangle on the bottom edge."""
    rect(x, y, w, h, fill, stroke, rx=0, sw=1.4)
    text(x + w / 2, y + h / 2 + 1, label, 10, "middle", "bold", stroke)
    line(f"M{x + w / 2 - 5},{y + h} L{x + w / 2},{y + h - 6} L{x + w / 2 + 5},{y + h}", stroke, 1.1)


REG_X, REG_W, REG_GAP, REG_H = CX + 132, 28, 6, 28
for row, (name, rng, fill, edge) in enumerate([("IssueQNormalOcc", "0 … 22", NORMAL, NORMAL_EDGE),
                                               ("LoadTailCnt", "0 … 10", TAIL, TAIL_EDGE)]):
    ry = CY + 30 + row * 38
    text(CX + 12, ry + 12, name, 12, weight="bold", color=edge)
    text(CX + 12, ry + 26, f"5-bit, {rng}" if row == 0 else f"4-bit, {rng}", 11, color=MUTED)
    for q in range(6):
        flop(REG_X + q * (REG_W + REG_GAP), ry, REG_W, REG_H, fill, edge, f"q{q}")

# D3 -> counters (reserve)
arrow(f"M560,{SY + SH} L560,{CY - 2}", CNT_EDGE)
text(568, 290, "IssueQNormalOcc++", 12, color=CNT_EDGE, weight="bold")
text(568, 305, "(reserve)", 12, color=CNT_EDGE)

# D4 -> counters (release on LoadTailQ dispatch)
arrow(f"M800,{SY + SH} L800,{CY - 2}", CNT_EDGE)
text(808, 290, "on LoadTailQ dispatch:", 12, color=CNT_EDGE, weight="bold")
text(808, 305, "IssueQNormalOcc--", 12, color=CNT_EDGE)
text(808, 320, "LoadTailCnt++", 12, color=CNT_EDGE)

# ---------------------------------------------------------------- dispatch stall
# counters -> compare (dispatch_stall, comb) -> FF -> dispatch_stall fan-out to D1/D2/D3
def cloud(x, y, w, h, fill, stroke, sw=1.8):
    """Combinational-logic cloud inside the (x, y, w, h) box, drawn clockwise with outward arcs."""
    p = lambda fx, fy: f"{x + fx * w:.1f},{y + fy * h:.1f}"
    arc = lambda rx, ry, fx, fy: f"A{rx * w:.1f},{ry * h:.1f} 0 0 1 {p(fx, fy)} "
    d = (f"M{p(0.12, 0.85)} " + arc(0.14, 0.30, 0.08, 0.38) + arc(0.16, 0.32, 0.33, 0.10)
         + arc(0.17, 0.30, 0.66, 0.10) + arc(0.16, 0.32, 0.92, 0.40) + arc(0.13, 0.28, 0.88, 0.86)
         + arc(0.21, 0.25, 0.50, 0.92) + arc(0.21, 0.25, 0.12, 0.85) + "Z")
    out.append(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


KX, KY, KW, KH = 290, 340, 220, 100  # credit check: pure logic → cloud
cloud(KX, KY, KW, KH, "#f8f0fc", STALL)
KC = KY + KH / 2
text(KX + KW / 2, KC - 12, "credit check", 13, "middle", "bold", STALL)
text(KX + KW / 2, KC + 4, "AllocBundleCnt", 12, "middle", color=STALL)
text(KX + KW / 2, KC + 19, "+ IssueQNormalOcc[q] > 22", 12, "middle", color=STALL)
arrow(f"M{CX},{KC} L{KX + 0.93 * KW},{KC}", STALL)
# Rename -> credit check (AllocBundleCnt comes straight from the D3 bundle)
RX = D3X + 110
arrow(f"M{RX},{SY + SH} L{RX},{KY + 0.20 * KH}", STALL)
text(RX + 6, 318, "AllocBundleCnt", 11, color=STALL, weight="bold")
text(KX + KW / 2, KY + KH + 22, "dispatch_stall (comb)", 12, "middle", color=STALL, italic=True)

FX, FY, FW, FH = 205, 365, 60, 50
rect(FX, FY, FW, FH, "#ffffff", STALL, rx=2, sw=2)
text(FX + FW / 2, FY + 22, "FF", 15, "middle", "bold", STALL)
text(FX + 8, FY + 40, "Q", 11, color=STALL)  # signal flows right → left
text(FX + FW - 8, FY + 40, "D", 11, "end", color=STALL)
line(f"M{FX + FW / 2 - 7},{FY + FH} L{FX + FW / 2},{FY + FH - 8} L{FX + FW / 2 + 7},{FY + FH}", STALL, 1.4)
text(FX + FW / 2, FY + FH + 16, "clk", 11, "middle", color=STALL)
arrow(f"M{KX + 0.07 * KW},{KC} L{FX + FW + 2},{FY + FH / 2}", STALL)

# dispatch_stall bus: FF output up to a horizontal bus, then into the bottom of D1/D2/D3
BUS_Y = 300
BUS_L = D1X - 28
line(f"M{FX},{FY + FH / 2} L{BUS_L},{FY + FH / 2} L{BUS_L},{BUS_Y}", STALL, 2.4)
line(f"M{BUS_L},{BUS_Y} L{D3X + 90},{BUS_Y}", STALL, 2.4)
for x in [D1X + SMW / 2, D2X + SMW / 2, D3X + 90]:
    arrow(f"M{x},{BUS_Y} L{x},{SY + SH + 2}", STALL, 2.2)
text(D2X + SMW + 8, BUS_Y - 8, "dispatch_stall", 13, weight="bold", color=STALL)

# ---------------------------------------------------------------- IQ
ROW = 9  # storage row height (one IQ entry)
N_NORMAL, N_TAIL = 22, 10


def storage(x, y, w, fields=None):
    """Draw an IQ as a storage array: 22 green (normal) rows, then 10 red (LoadTailQ) rows."""
    for i in range(N_NORMAL + N_TAIL):
        tail = i >= N_NORMAL
        rect(x, y + i * ROW, w, ROW, TAIL if tail else NORMAL,
             TAIL_EDGE if tail else NORMAL_EDGE, rx=0, sw=0.7)
    if fields:  # vertical field dividers
        fx = x
        for fw in fields[:-1]:
            fx += fw
            out.append(f'<line x1="{fx}" y1="{y}" x2="{fx}" y2="{y + 32 * ROW}" '
                       f'stroke="{MUTED}" stroke-width="0.6" opacity="0.6"/>')
    # region outlines
    rect(x, y, w, N_NORMAL * ROW, "none", NORMAL_EDGE, rx=0, sw=2)
    rect(x, y + N_NORMAL * ROW, w, N_TAIL * ROW, "none", TAIL_EDGE, rx=0, sw=2)


rect(IQX, 85, IQW, 330, "#ffffff", INK, sw=1.4)
AX, AW, AY = IQX + 225, 120, 100
storage(AX, AY, AW, fields=[14, 38, 38, 30])
text(AX + AW / 2, AY + 32 * ROW + 16, "V | src1 | src2 | uop", 11, "middle", color=MUTED)
# Normal region description
text(IQX + 16, 126, "Normal entries × 22", 15, weight="bold", color=NORMAL_EDGE)
lines(IQX + 16, 150, [
    "Wakeup CAM: ALL producers",
    "• 1C ALU wakeup (critical)",
    "• Load wakeup",
], size=13)
# Tail region description
text(IQX + 16, 316, "LoadTailQ × 10", 15, weight="bold", color=TAIL_EDGE)
lines(IQX + 16, 340, [
    "Wakeup CAM: LOAD only",
    "• no 1C ALU wakeup",
    "→ cheap entry",
], size=13)

# D4 -> IQ placement arrows
arrow(f"M{D4X + D4W},150 L{IQX + 14},150", NORMAL_EDGE, 2.2)
text(D4X + D4W + 4, 142, "Normal", 12, color=NORMAL_EDGE, weight="bold")
arrow(f"M{D4X + D4W},230 L985,230 L985,330 L{IQX + 14},330", TAIL_EDGE, 2.2)
text(895, 360, "LoadTailQ", 12, color=TAIL_EDGE, weight="bold")
text(895, 375, "(1st priority)", 12, color=TAIL_EDGE)

# Wakeup buses (right side)
bx_alu, bx_ld = IQX + IQW + 50, IQX + IQW + 105
out.append(f'<line x1="{bx_alu}" y1="95" x2="{bx_alu}" y2="290" stroke="{ALU_BUS}" stroke-width="4"/>')
out.append(f'<line x1="{bx_ld}" y1="95" x2="{bx_ld}" y2="390" stroke="{LD_BUS}" stroke-width="4"/>')
arrow(f"M{bx_alu},170 L{AX + AW + 2},170", ALU_BUS, 2.2)
arrow(f"M{bx_ld},230 L{AX + AW + 2},230", LD_BUS, 2.2)
arrow(f"M{bx_ld},345 L{AX + AW + 2},345", LD_BUS, 2.2)
text(bx_alu, 308, "ALU 1C", 12, "middle", "bold", ALU_BUS)
text(bx_alu, 322, "wakeup", 12, "middle", color=ALU_BUS)
text(bx_ld, 408, "Load", 12, "middle", "bold", LD_BUS)
text(bx_ld, 422, "wakeup", 12, "middle", color=LD_BUS)

# Remaining 5 ALU IQs, drawn small (same structure as IQ 0)
SX, SAW, SGAP = 1522, 26, 10
for n in range(1, 6):
    x = SX + (n - 1) * (SAW + SGAP)
    text(x + SAW / 2, 96, f"IQ{n}", 11, "middle", "bold")
    storage(x, 102, SAW)
text(SX + 85, 412, "22 green + 10 red each", 12, "middle", color=MUTED, italic=True)
text(SX + 85, 430, "same wakeup & credits", 12, "middle", color=MUTED, italic=True)
text(SX + 85, 445, "as IQ 0", 12, "middle", color=MUTED, italic=True)

# Legend
rect(IQX + 70, 430, 12, 12, NORMAL, NORMAL_EDGE, rx=0)
text(IQX + 88, 441, "Normal entry", 12)
rect(IQX + 190, 430, 12, 12, TAIL, TAIL_EDGE, rx=0)
text(IQX + 208, 441, "LoadTailQ entry", 12)

# IQ dealloc -> counters
arrow(f"M{IQX + 40},415 L{IQX + 40},470 L{CX + CW - 40},470 L{CX + CW - 40},{CY + CH + 2}", CNT_EDGE, dash="5,4")
text(IQX - 160, 488, "IQ dealloc → IssueQNormalOcc-- / LoadTailCnt--", 12, color=CNT_EDGE, weight="bold")

# ---------------------------------------------------------------- pipe-stage boundaries
# grey dashed verticals between stages, inserted first so every box draws over them
for bx in [D1X - 18, (D1X + SMW + D2X) / 2, (D2X + SMW + D3X) / 2, (D3X + D3W + D4X) / 2, IQX - 8]:
    out.insert(0, f'<line x1="{bx}" y1="46" x2="{bx}" y2="492" stroke="#6c757d" '
                  f'stroke-width="1.8" stroke-dasharray="7,5"/>')

# ---------------------------------------------------------------- bottom notes (not shifted)
N_SHIFTED = len(out)
BY = 512
# thin divider between the diagram and the annotations
out.append(f'<line x1="30" y1="{BY - 12}" x2="{W - 30}" y2="{BY - 12}" stroke="#d9dee5" stroke-width="1"/>')


def note(x, title, body, accent):
    """Annotation: thin accent rule on the left, coloured title, muted body — no box."""
    out.append(f'<line x1="{x}" y1="{BY + 4}" x2="{x}" y2="{BY + 18 + 17 * len(body)}" '
               f'stroke="{accent}" stroke-width="3" stroke-linecap="round"/>')
    text(x + 14, BY + 16, title, 14, weight="bold", color=accent)
    lines(x + 14, BY + 38, body, size=12, gap=17, color=MUTED)


note(30, "Other IssueQs (no LoadTailQ)",
     ["AGU IQ × 4 — Normal entries only",
      "STD IQ × 2 — Normal entries only"], MUTED)
note(420, "ALU capacity (6 IQs)",
     ["6 × 22 = 132 normal  +  6 × 10 = 60 LoadTailQ",
      "= 192 entries; 31% without ALU wakeup load"], STAGE_EDGE)
note(810, "Conservative dispatch stall (D3)",
     ["Eligibility is unknown at D3, so dispatch_stall assumes",
      "every uop is Normal (not LoadTailQ)."], NOTE_EDGE)
note(1200, "Potential future optimizations",
     ["• Add LoadTailQ entries to the AGU / STD IssueQs",
      "• Promote to LoadTailQ: direct load dependents",
      "  that issued and were cancelled by the load",
      "• Promote the dependency chain (beyond direct deps)"], OPT)

# ---------------------------------------------------------------- emit
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
       f'font-family="Inter, Helvetica, Arial, sans-serif">',
       markers([INK, STAGE_EDGE, CNT_EDGE, NORMAL_EDGE, TAIL_EDGE, ALU_BUS, LD_BUS, STALL]),
       f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
       f'<g transform="translate({-SHIFT},0)">', *out[:N_SHIFTED], "</g>",
       *out[N_SHIFTED:], "</svg>"]

dest = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "figs" / "loadtailq_pipeline.svg"
dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text("\n".join(svg))
print(dest)
