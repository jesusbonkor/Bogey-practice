#!/usr/bin/env python3
"""data.js 의 실음 MIDI 를 인쇄 악보(조표 포함)에 맞춰 바로잡는다.

파트 연습 앱의 소리는 `_analysis/pdfnotes.json`(인쇄 악보에서 읽은 음이름·임시표)를
바탕으로 만들어졌는데, 조표의 임시표(트롬본 내림나장조의 E♭·B♭)가 반영되지 않아
트롬본 64개 음이 반음 높게(E♮) 잡혀 있었다. 인쇄 악보와 소리가 같아지도록 고친다.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARTS = ["tpt1", "tpt2", "euph1", "euph2", "tbn", "tuba"]
SRC = ["P1", "P2", "P3", "P4", "P5", "P6"]
OFF = {"tpt1": 2, "tpt2": 2, "euph1": 14, "euph2": 14, "tbn": 0, "tuba": 26}
FIFTHS = {"tpt1": 0, "tpt2": 0, "euph1": 0, "euph2": 0, "tbn": -2, "tuba": 0}
LETTER = {"C": 0, "D": 1, "E": 2, "F": 3, "G": 4, "A": 5, "B": 6}
SEMI = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
KEY_ACC = {0: {}, -2: {"B": -1, "E": -1}}
ACC_OF = {"\u266f": 1, "#": 1, "\u266d": -1, "b": -1, "\u266e": 0, None: 0, "": 0}


def main():
    dj = os.path.join(ROOT, "data.js")
    s = open(dj).read()
    D = json.loads(s[s.index("{"):].rstrip().rstrip(";"))
    pn = json.load(open(os.path.join(ROOT, "_analysis", "pdfnotes.json")))
    fixed = []
    for pid, P in zip(PARTS, SRC):
        key = KEY_ACC[FIFTHS[pid]]
        for bi in range(44):
            notes = D["notes"][pid][bi]
            pdf = pn[str(bi + 1)][P]["notes"]
            if len(notes) != len(pdf):
                continue
            for e, x in zip(notes, pdf):
                m = re.match(r"^([A-G])([#b\u266f\u266d\u266e]?)(-?\d)$", x["p"])
                letter, octv = m.group(1), int(m.group(3))
                eff = ACC_OF.get(x.get("acc"), 0) if x.get("acc") else key.get(letter, 0)
                want = 12 * (octv + 1) + SEMI[letter] + eff - OFF[pid]
                if want != e["m"]:
                    fixed.append((pid, bi + 1, x["p"], x.get("acc"), e["m"], want))
                    e["m"] = want
    open(dj, "w").write("window.BOGEY = " + json.dumps(D, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print("fixed", len(fixed), "notes")
    for f in fixed[:10]:
        print("  ", f)
    print("file", os.path.getsize(dj), "bytes")


if __name__ == "__main__":
    main()
