#!/usr/bin/env python3
"""Bravura(SMuFL) 글리프 → SVG path 문자열 (glyphs.js)

오선·음표·쉼표·임시표를 폰트 없이 그리기 위해 필요한 글리프만 뽑아
window.BOGEY_GLYPHS 에 담는다. 좌표는 폰트 단위(1 em = 1000 unit,
오선 한 칸 = 250 unit) 그대로이고, 화면에서는 scale(sp/250) 로 맞춘다.
"""
import json
import os
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONT = "/workspace/scores/colonel-bogey-march-brass-sextet/work/eng44/Bravura.otf"
OUT = os.path.join(ROOT, "glyphs.js")

WANT = {
    "gClef": 0xE050,
    "fClef": 0xE062,
    "noteheadBlack": 0xE0A2,
    "noteheadHalf": 0xE0A3,
    "augDot": 0xE1E7,
    "flat": 0xE260,
    "natural": 0xE261,
    "sharp": 0xE262,
    "restWhole": 0xE4E3,
    "restHalf": 0xE4E4,
    "restQuarter": 0xE4E5,
    "rest8th": 0xE4E6,
    "rest16th": 0xE4E7,
    "flag8thUp": 0xE240,
    "flag8thDown": 0xE241,
    "flag16thUp": 0xE242,
    "flag16thDown": 0xE243,
}

font = TTFont(FONT)
cmap = font.getBestCmap()
gs = font.getGlyphSet()

def num(v):
    v = round(v, 1)
    if v == int(v):
        return str(int(v))
    return ("%.1f" % v).rstrip("0").rstrip(".")

out = {}
sizes = {}
for name, cp in WANT.items():
    gname = cmap[cp]
    pen = SVGPathPen(gs, ntos=num)
    gs[gname].draw(pen)
    d = pen.getCommands()
    out[name] = d
    sizes[name] = len(d)

js = ("/* Bravura(SMuFL) 글리프 path — tools/make_glyphs.py 로 생성. 1 em = 1000, 오선 한 칸 = 250 */\n"
      "window.BOGEY_GLYPHS = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
with open(OUT, "w") as f:
    f.write(js)
print("wrote", OUT, os.path.getsize(OUT), "bytes")
for k, v in sorted(sizes.items(), key=lambda x: -x[1]):
    print("  %-14s %6d" % (k, v))
