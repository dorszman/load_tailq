#!/usr/bin/env python3
"""Build the LoadTailQ slide deck (LoadTailQ.pptx) with the pipeline SVG embedded.

Usage: PYTHONPATH=.pylib python3 scripts/build_deck.py
Needs python-pptx and cairosvg (installed into .pylib/, see README note in commit).
"""
from pathlib import Path

import cairosvg
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.package import Part
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SVG = ROOT / "figs" / "loadtailq_pipeline.svg"
PNG = ROOT / "figs" / "loadtailq_pipeline.png"
OUT = ROOT / "LoadTailQ.pptx"

# Palette — shared with the pipeline drawing
NAVY = "14213D"
INK = "1F2933"
MUTED = "52606D"
LIGHT = "F1F3F5"
BLUE = "3E6FB0"
GREEN = "2B8A3E"
GREEN_T = "D3F9D8"
RED = "C92A2A"
RED_T = "FFE3E3"
PURPLE = "862E9C"
ORANGE = "E67700"
AMBER = "B08900"
AMBER_T = "FFF8DB"
TEAL = "0B7285"
ON_DARK = "D9E2EC"
ON_DARK_MUTED = "9FB3C8"

HEAD = "Arial"
BODY = "Calibri"
MONO = "Courier New"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


# ---------------------------------------------------------------- helpers
def rgb(h):
    return RGBColor.from_string(h)


def background(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = rgb(color)


def textbox(slide, x, y, w, h, paras, size=16, color=INK, font=BODY, bold=False,
            align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space_after=6, name=None):
    """paras: list of str | list of (text, {overrides}) runs | dict(runs=..., bullet=True)."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        bullet = False
        if isinstance(para, dict):
            bullet, para = para.get("bullet", False), para["runs"]
        runs = [(para, {})] if isinstance(para, str) else para
        for text, o in runs:
            r = p.add_run()
            r.text = text
            f = r.font
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", False)
            f.name = o.get("font", font)
            f.color.rgb = rgb(o.get("color", color))
        if bullet:
            set_bullet(p, color)
    return tb


def set_bullet(p, color):
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(Emu(Inches(0.28))))
    pPr.set("indent", str(-Emu(Inches(0.28))))
    clr = etree.SubElement(pPr, qn("a:buClr"))
    etree.SubElement(clr, qn("a:srgbClr")).set("val", color)
    etree.SubElement(pPr, qn("a:buFont")).set("typeface", "Arial")
    etree.SubElement(pPr, qn("a:buChar")).set("char", "•")


def box(slide, x, y, w, h, fill, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08, name=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        s.name = name
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(1.5)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    return s


def arrow(slide, x1, y1, x2, y2, color, width=2.25):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    etree.SubElement(c.line._get_or_add_ln(), qn("a:tailEnd")).set("type", "triangle")
    return c


def number_badge(slide, x, y, n, color, d=0.5):
    s = box(slide, x, y, d, d, color, shape=MSO_SHAPE.OVAL)
    tf = s.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = str(n)
    r.font.size, r.font.bold, r.font.name = Pt(18), True, HEAD
    r.font.color.rgb = rgb("FFFFFF")
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE


def storage(slide, x, y, w, row_h, line="FFFFFF"):
    """Visual motif: an IssueQ as a storage array, 22 green Normal rows over 10 red LoadTailQ rows."""
    for i in range(32):
        tail = i >= 22
        s = box(slide, x, y + i * row_h, w, row_h, RED_T if tail else GREEN_T,
                shape=MSO_SHAPE.RECTANGLE)
        s.line.color.rgb = rgb(RED if tail else GREEN)
        s.line.width = Pt(0.5)


def title(slide, text):
    textbox(slide, 0.6, 0.45, 12.1, 0.8, [text], size=34, bold=True, font=HEAD, color=INK,
            anchor=MSO_ANCHOR.MIDDLE, name="Title")


def footer(slide, n, dark=False):
    c = ON_DARK_MUTED if dark else MUTED
    textbox(slide, 0.6, 6.95, 6, 0.3, ["LoadTailQ"], size=10, color=c)
    textbox(slide, 11.7, 6.95, 1.0, 0.3, [str(n)], size=10, color=c, align=PP_ALIGN.RIGHT)


def content_slide(n, heading):
    s = prs.slides.add_slide(BLANK)
    background(s, "FFFFFF")
    title(s, heading)
    footer(s, n)
    return s


def embed_svg(pic, svg_bytes, name):
    """Attach the original SVG to a picture (PowerPoint 2016+ shows the vector, others the PNG)."""
    part = pic.part
    svg_part = Part(PackURI(f"/ppt/media/{name}"), "image/svg+xml", part.package, svg_bytes)
    rid = part.relate_to(svg_part, RT.IMAGE)
    blip = pic._element.xpath(".//a:blip")[0]
    ext_lst = etree.SubElement(blip, qn("a:extLst"))
    ext = etree.SubElement(ext_lst, qn("a:ext"))
    ext.set("uri", "{96DAC541-7B7A-43D3-8B79-37D633B846F1}")
    svg_blip = etree.SubElement(
        ext, "{http://schemas.microsoft.com/office/drawing/2016/SVG/main}svgBlip",
        nsmap={"asvg": "http://schemas.microsoft.com/office/drawing/2016/SVG/main"})
    svg_blip.set(qn("r:embed"), rid)


# ---------------------------------------------------------------- 1. title
s = prs.slides.add_slide(BLANK)
background(s, NAVY)
textbox(s, 0.8, 2.0, 9.5, 0.4, ["Micro-architecture feature review"], size=16, color=ON_DARK_MUTED)
textbox(s, 0.8, 2.45, 9.5, 1.1, ["LoadTailQ"], size=60, bold=True, font=HEAD, color="FFFFFF")
textbox(s, 0.8, 3.7, 9.0, 1.2,
        ["Load-only-wakeup IssueQ entries: more scheduler capacity "
         "without growing the 1-cycle ALU wakeup loop"], size=22, color=ON_DARK)
storage(s, 11.0, 1.45, 0.9, 0.14)
textbox(s, 10.2, 6.05, 2.5, 0.3, ["one ALU IssueQ: 22 + 10"], size=11, color=ON_DARK_MUTED, align=PP_ALIGN.CENTER)
s.notes_slide.notes_text_frame.text = (
    "LoadTailQ classifies part of each ALU IssueQ as simpler entries that only receive wakeups from loads. "
    "Uops that never need an ALU wakeup are steered there first.")

# ---------------------------------------------------------------- 2. problem
s = content_slide(2, "The 1-cycle ALU wakeup loop caps IssueQ size")
textbox(s, 0.6, 1.6, 5.9, 4.8, [
    {"runs": "Every IssueQ entry compares its source tags against every producer: all ALU ports and all load ports",
     "bullet": True},
    {"runs": "Back-to-back dependent ALU uops need wakeup → select → execute closed in one cycle", "bullet": True},
    {"runs": "More entries mean more CAM load and longer wires on that critical loop", "bullet": True},
    {"runs": [("IssueQ capacity is bounded by ", {}), ("ALU wakeup timing", {"bold": True}),
              (", not by storage", {})], "bullet": True},
], size=18, space_after=14)

# wakeup → select → execute loop
for (bx, by, label, sub) in [(7.2, 1.9, "Wakeup", "tag CAM, all entries"),
                             (10.3, 1.9, "Select", "pick ready uops"),
                             (8.75, 4.2, "ALU execute", "1-cycle latency")]:
    b = box(s, bx, by, 2.3, 1.0, LIGHT, line=BLUE)
    textbox(s, bx, by + 0.14, 2.3, 0.4, [label], size=18, bold=True, color=INK, align=PP_ALIGN.CENTER)
    textbox(s, bx, by + 0.55, 2.3, 0.3, [sub], size=12, color=MUTED, align=PP_ALIGN.CENTER)
arrow(s, 9.5, 2.4, 10.28, 2.4, BLUE)
arrow(s, 11.2, 2.92, 10.4, 4.18, BLUE)
arrow(s, 8.75, 4.55, 8.0, 2.92, ORANGE, 3)
textbox(s, 6.3, 3.7, 1.85, 0.6, ["result tag", "broadcast"], size=12, color=ORANGE, align=PP_ALIGN.RIGHT,
        space_after=0)
textbox(s, 8.75, 3.08, 2.3, 0.5, ["must close in 1 cycle"], size=14, bold=True, color=ORANGE,
        align=PP_ALIGN.CENTER)
textbox(s, 7.2, 5.55, 5.4, 0.8,
        [[("Load wakeup ", {"bold": True, "color": BLUE}),
          ("comes after a multi-cycle load-to-use latency, so it has far more timing slack.", {})]],
        size=14, color=MUTED)
s.notes_slide.notes_text_frame.text = (
    "The critical path is the ALU wakeup-select loop. Growing the IssueQ adds comparators and wire to it. "
    "Load wakeups are far less critical.")

# ---------------------------------------------------------------- 3. key idea
s = content_slide(3, "Many uops only ever wait on loads")
box(s, 0.6, 1.55, 12.1, 1.45, LIGHT)
textbox(s, 0.9, 1.72, 11.5, 0.5,
        [[("LoadTailQ-eligible  ⇔  every source is ", {}), ("ReadyOnDispatch", {"bold": True, "color": BLUE}),
          ("  or  ", {}), ("produced by a load", {"bold": True, "color": RED})]], size=20, color=INK)
textbox(s, 0.9, 2.45, 11.5, 0.4,
        ["ReadyOnDispatch: at rename, a mapping ATAG → VFB/ZLC eligibility marks the source as ready on dispatch"],
        size=14, color=MUTED)

for (cx, fill, edge, head, n, items) in [
    (0.6, GREEN_T, GREEN, "Normal entry", "22",
     ["Wakeup from all producers", "1-cycle ALU wakeup (timing critical)", "Load wakeup"]),
    (6.85, RED_T, RED, "LoadTailQ entry", "10",
     ["Wakeup from loads only", "No 1-cycle ALU wakeup: cheap entry", "Eligible uops dispatch here first"]),
]:
    box(s, cx, 3.25, 5.85, 3.3, fill)
    textbox(s, cx + 0.35, 3.5, 3.8, 0.5, [head], size=22, bold=True, font=HEAD, color=edge)
    textbox(s, cx + 0.35, 4.2, 3.9, 2.2, [{"runs": t, "bullet": True} for t in items], size=16, space_after=8)
    textbox(s, cx + 4.1, 3.55, 1.5, 1.0, [n], size=54, bold=True, font=HEAD, color=edge, align=PP_ALIGN.RIGHT)
    textbox(s, cx + 3.6, 4.6, 2.0, 0.3, ["per ALU IssueQ"], size=12, color=MUTED, align=PP_ALIGN.RIGHT)
s.notes_slide.notes_text_frame.text = (
    "A uop whose sources are all ready on dispatch or load-produced never needs an ALU wakeup, "
    "so it can live in an entry that only snoops the load wakeup buses.")

# ---------------------------------------------------------------- 4. pipeline figure (embedded SVG)
s = content_slide(4, "Dispatch pipeline and credit accounting")
svg_bytes = SVG.read_bytes()
# raster fallback: map the SVG's font stack to a metric-compatible Arial so text widths match
raster_svg = svg_bytes.replace(b'font-family="Inter, Helvetica, Arial, sans-serif"',
                               b'font-family="Liberation Sans, Arial"')
cairosvg.svg2png(bytestring=raster_svg, write_to=str(PNG), output_width=4800, background_color="white")
pic_w = 12.4
pic = s.shapes.add_picture(str(PNG), Inches((13.333 - pic_w) / 2), Inches(1.5), width=Inches(pic_w))
pic.name = "LoadTailQ pipeline"
embed_svg(pic, svg_bytes, "loadtailq_pipeline.svg")
s.notes_slide.notes_text_frame.text = (
    "D1/D2 decode, D3 rename reserves a Normal credit, D4 dispatch computes ReadyOnDispatch and places the uop. "
    "The credit check is flopped and fans out as dispatch_stall to D1/D2/D3.")

# ---------------------------------------------------------------- 5. rename reserves, dispatch places
s = content_slide(5, "Rename reserves a Normal entry, Dispatch decides")
cols = [
    ("D3 — Rename", BLUE, [("Eligibility unknown → assume Normal", BODY)],
     ["IssueQNormalOcc[q]++"]),
    ("D4 — Dispatch", BLUE, [("Compute ReadyOnDispatch", BODY), ("Eligible and LoadTailQ free → LoadTailQ", BODY)],
     ["IssueQNormalOcc--", "LoadTailCnt++"]),
    ("IssueQ dealloc", BLUE, [("Entry leaves the IssueQ", BODY)],
     ["IssueQNormalOcc--  or", "LoadTailCnt--"]),
]
CW, CG = 3.75, 0.425
for i, (head, color, prose, eqs) in enumerate(cols):
    cx = 0.6 + i * (CW + CG)
    box(s, cx, 1.6, CW, 3.15, LIGHT)
    number_badge(s, cx + 0.3, 1.85, i + 1, color)
    textbox(s, cx + 0.95, 1.9, CW - 1.1, 0.45, [head], size=20, bold=True, font=HEAD, anchor=MSO_ANCHOR.MIDDLE)
    textbox(s, cx + 0.3, 2.6, CW - 0.6, 1.1, [t for t, _ in prose], size=16, space_after=4)
    textbox(s, cx + 0.3, 3.75, CW - 0.6, 0.9, eqs, size=15, font=MONO, color=PURPLE, bold=True, space_after=2)
    if i < 2:
        arrow(s, cx + CW + 0.05, 3.17, cx + CW + CG - 0.05, 3.17, MUTED, 2)

box(s, 0.6, 5.05, 12.1, 0.75, "F8F0FC")
textbox(s, 0.9, 5.05, 11.5, 0.75,
        [[("dispatch_stall", {"bold": True, "font": MONO, "color": PURPLE}),
          ("  =  ", {}), ("AllocBundleCnt + IssueQNormalOcc > 22", {"font": MONO, "color": PURPLE}),
          ("   — flopped, then stalls D1 / D2 / D3", {"color": MUTED})]],
        size=16, anchor=MSO_ANCHOR.MIDDLE)
box(s, 0.6, 5.95, 12.1, 0.75, AMBER_T)
textbox(s, 0.9, 5.95, 11.5, 0.75,
        [[("Conservative: ", {"bold": True, "color": AMBER}),
          ("eligibility is unknown at D3, so dispatch_stall assumes every uop is Normal (not LoadTailQ).", {})]],
        size=16, anchor=MSO_ANCHOR.MIDDLE)
s.notes_slide.notes_text_frame.text = (
    "Because a Normal credit is already reserved at D3, the LoadTailQ dispatch at D4 never needs to stall; "
    "it simply returns the Normal credit and takes a LoadTailQ credit.")

# ---------------------------------------------------------------- 6. capacity
s = content_slide(6, "60 of 192 ALU IssueQ entries skip the ALU wakeup")
stats = [("132", GREEN, "Normal entries", "6 ALU IssueQs × 22"),
         ("60", RED, "LoadTailQ entries", "6 ALU IssueQs × 10"),
         ("31%", BLUE, "of ALU capacity", "off the 1-cycle wakeup network")]
for i, (num, color, lab, sub) in enumerate(stats):
    sx = 0.6 + i * 2.7
    textbox(s, sx, 1.75, 2.5, 1.1, [num], size=60, bold=True, font=HEAD, color=color)
    textbox(s, sx, 2.95, 2.5, 0.4, [lab], size=18, bold=True)
    textbox(s, sx, 3.35, 2.5, 0.6, [sub], size=14, color=MUTED)
textbox(s, 0.6, 4.6, 7.6, 1.2, [
    {"runs": [("AGU IssueQ × 4", {"bold": True}), (" and ", {}), ("STD IssueQ × 2", {"bold": True}),
              (": Normal entries only", {})], "bullet": True},
    {"runs": "The LoadTailQ adds no comparators to the 1-cycle ALU wakeup buses", "bullet": True},
], size=16, space_after=8)
for q in range(6):  # the six ALU IssueQs as storage arrays
    storage(s, 8.75 + q * 0.68, 1.75, 0.46, 0.135)
    textbox(s, 8.75 + q * 0.68 - 0.1, 6.15, 0.66, 0.3, [f"IQ{q}"], size=11, color=MUTED, align=PP_ALIGN.CENTER)
s.notes_slide.notes_text_frame.text = (
    "Across the six ALU IssueQs, 60 entries only snoop load wakeups. That is the capacity gained "
    "without loading the critical ALU wakeup network.")

# ---------------------------------------------------------------- 7. future optimizations
s = prs.slides.add_slide(BLANK)
background(s, NAVY)
textbox(s, 0.8, 0.9, 10.0, 0.9, ["Potential future optimizations"], size=36, bold=True, font=HEAD, color="FFFFFF")
items = [
    ("Add LoadTailQ entries to the AGU / STD IssueQs", "Address and store-data uops that only wait on loads"),
    ("Promote direct load dependents to the LoadTailQ", "Uops that issued and were cancelled by the load"),
    ("Promote the dependency chain", "Extend promotion beyond the direct dependents"),
]
for i, (head, sub) in enumerate(items):
    iy = 2.3 + i * 1.3
    number_badge(s, 0.8, iy, i + 1, TEAL, d=0.6)
    textbox(s, 1.65, iy - 0.02, 8.4, 0.45, [head], size=22, bold=True, color="FFFFFF")
    textbox(s, 1.65, iy + 0.48, 8.4, 0.4, [sub], size=16, color=ON_DARK_MUTED)
storage(s, 11.0, 1.45, 0.9, 0.14)
footer(s, 7, dark=True)
s.notes_slide.notes_text_frame.text = (
    "Open directions: extend the LoadTailQ to the AGU/STD IssueQs, and re-steer load dependents "
    "(and later their chains) into LoadTailQ entries after a load cancel.")

prs.save(OUT)
print(OUT)
