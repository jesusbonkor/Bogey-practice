#!/usr/bin/env python3
"""보기 대령 행진곡 — 파트보(오선) 데이터 생성 → score.js

앱이 실제로 들려주는 음(data.js 의 t·d·m)과, 인쇄 파트에서 읽어 낸 음이름·
임시표(_analysis/pdfnotes.json 의 p·acc)를 합쳐 오선에 그릴 수 있는 형태로
미리 계산해 둔다.

  · 음길이 = 다음 음이 시작할 때까지(0.5박 이내의 짧은 틈은 붙여 적는다).
    그보다 큰 틈은 쉼표로 채운다. → 화면의 빨간 재생선과 소리가 정확히 맞는다.
  · 소리 길이가 적힌 길이보다 짧으면 스타카토 점을 찍는다(인쇄 악보와 같은 모양).
  · 음자리표·조표는 인쇄 악보 그대로
      트럼펫 1·2, 유포늄 1·2, 튜바 : 높은음자리표, 조표 없음(다장조 기보)
      트롬본                        : 낮은음자리표, 내림나장조(♭2)
  · 마디 안에서 임시표가 유효한 동안은 다시 찍지 않고, 조표와 같아지면 ♮ 를 찍는다.

출력: score.js  window.BOGEY_SCORE
  parts[pid] = {clef, fifths, mid, bars:[[item,...] x44]}
  item = [kind, t16, d16, step, acc, art, tie]
    kind 0=음 1=쉼표 / t16·d16 = 16분음표 단위 / step = 가운데선 기준 온음계 단
    acc 0=없음 1=♯ 2=♭ 3=♮ / art 1=스타카토 / tie 1=앞 음에서 이어짐
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

PARTS = ["tpt1", "tpt2", "euph1", "euph2", "tbn", "tuba"]
SRC = ["P1", "P2", "P3", "P4", "P5", "P6"]
CLEF = {"tpt1": "G", "tpt2": "G", "euph1": "G", "euph2": "G", "tbn": "F", "tuba": "G"}
FIFTHS = {"tpt1": 0, "tpt2": 0, "euph1": 0, "euph2": 0, "tbn": -2, "tuba": 0}
OFF = {"tpt1": 2, "tpt2": 2, "euph1": 14, "euph2": 14, "tbn": 0, "tuba": 26}
LETTER = {"C": 0, "D": 1, "E": 2, "F": 3, "G": 4, "A": 5, "B": 6}
SEMI = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
KEY_ACC = {0: {}, -2: {"B": -1, "E": -1}}
ACC_OF = {"\u266f": 1, "#": 1, "\u266d": -1, "b": -1, "\u266e": 0, None: 0, "": 0}
ACC_CODE = {1: 1, -1: 2}                 # 1=♯ 2=♭
NATURAL = 3


def read_data():
    s = open(os.path.join(ROOT, "data.js")).read()
    return json.loads(s[s.index("{"):].rstrip().rstrip(";"))


def read_pdf():
    return json.load(open(os.path.join(ROOT, "_analysis", "pdfnotes.json")))


def parse_p(name):
    m = re.match(r"^([A-G])([#b\u266f\u266d\u266e]?)(-?\d)$", name)
    if not m:
        raise ValueError("pitch ? " + name)
    return m.group(1), int(m.group(3))


def split_note(t, dur):
    """한 음을 겹줄(붙임줄) 없이 적을 수 있는 음가로 나눈다 (16분 단위 정수)."""
    out = []
    rem = dur
    while rem > 0:
        if rem >= 16 and t == 0:
            v = 16
        elif rem >= 12 and t == 0:
            v = 12                     # 겹점 2분음표
        elif rem >= 8 and t % 8 == 0:
            v = 8
        elif rem >= 6 and t % 2 == 0:
            v = 6                      # 점4분음표
        elif rem >= 4:
            v = 4
        elif rem >= 3:
            v = 3                      # 점8분음표
        elif rem >= 2:
            v = 2
        else:
            v = 1
        out.append((t, v))
        t += v
        rem -= v
    return out


def split_rest(t, dur):
    """쉼표를 박 경계에 맞춰 표준 쉼표 값으로 나눈다."""
    out = []
    while dur > 0:
        to_beat = 4 - (t % 4) if t % 4 else 4     # 이번 박 끝까지
        chunk = min(dur, to_beat)
        rem = chunk
        while rem > 0:
            if rem >= 16:
                v = 16
            elif rem >= 8:
                v = 8
            elif rem >= 4:
                v = 4
            elif rem >= 2:
                v = 2
            else:
                v = 1
            out.append((t, v))
            t += v
            rem -= v
        dur -= chunk
    return out


def main():
    D = read_data()
    pn = read_pdf()
    score = {"parts": {}, "marks": D["marks"], "dyn": D["dyn"],
             "repeatStarts": [3, 20], "repeatEnds": [18, 27],
             "ending1": [18, 27], "ending2": [19, 28], "finalBar": 44}
    warn = []
    problems = []
    for pid, P in zip(PARTS, SRC):
        clef = CLEF[pid]
        mid = 34 if clef == "G" else 22          # 가운데선: B4 / D3
        key = KEY_ACC[FIFTHS[pid]]
        bars = []
        for bi in range(44):
            notes = D["notes"][pid][bi]
            pdf = pn[str(bi + 1)][P]["notes"]
            if len(notes) != len(pdf):
                problems.append((pid, bi + 1, len(notes), len(pdf)))
            items = []
            acc_state = {}
            for i, n in enumerate(notes):
                t = int(round(n["t"] * 4))
                nt = int(round(notes[i + 1]["t"] * 4)) if i + 1 < len(notes) else 16
                d = max(1, int(round(n["d"] * 4)))
                gap = nt - (t + d)
                if 0 <= gap <= 2 and nt > t:            # 0.5박 이내 = 붙여 적기
                    dur = nt - t
                    art = 1 if (dur - d) >= 1 else 0
                else:
                    dur = d
                    art = 0
                letter, octv = parse_p(pdf[i]["p"])
                step = (octv * 7 + LETTER[letter]) - mid
                # 임시표는 실제 소리(m)에서 거꾸로 계산 — 화면과 소리가 어긋나지 않게
                base = key.get(letter, 0)
                eff = n["m"] + OFF[pid] - (12 * (octv + 1) + SEMI[letter])
                if eff not in (-1, 0, 1):
                    eff = pdf[i].get("acc") and ACC_OF.get(pdf[i].get("acc"), base) or base
                prev = acc_state.get((letter, octv), base)
                if eff != prev:
                    acccode = ACC_CODE.get(eff, NATURAL)
                else:
                    acccode = 0
                acc_state[(letter, octv)] = eff
                written = 12 * (octv + 1) + SEMI[letter] + eff
                if written - OFF[pid] != n["m"]:
                    warn.append((pid, bi + 1, i, pdf[i]["p"], pdf[i].get("acc"), written - OFF[pid], n["m"]))
                segs = split_note(t, dur)
                for k, (st, sv) in enumerate(segs):
                    items.append([0, st, sv, step, acccode if k == 0 else 0, art, 1 if k else 0])
                if gap > 2:                               # 진짜 쉼표
                    for (rt, rv) in split_rest(t + d, gap):
                        items.append([1, rt, rv, 0, 0, 0, 0])
            last = 0
            for it in items:
                last = max(last, it[1] + it[2])
            if last < 16:
                for (rt, rv) in split_rest(last, 16 - last):
                    items.append([1, rt, rv, 0, 0, 0, 0])
            items.sort(key=lambda z: (z[1], z[0]))
            # 마디 첫머리 쉼표
            if items and items[0][1] > 0:
                lead = []
                for (rt, rv) in split_rest(0, items[0][1]):
                    lead.append([1, rt, rv, 0, 0, 0, 0])
                items = lead + items
            # 아주 짧은 쉼표(16분)가 박 경계에서 끝나면 앞 음에 붙여 표기를 깔끔하게
            merged = []
            for it in items:
                if (it[0] == 1 and it[2] <= 1 and (it[1] + it[2]) % 4 == 0
                        and merged and merged[-1][0] == 0
                        and merged[-1][1] + merged[-1][2] == it[1]):
                    merged[-1][2] += it[2]
                    continue
                merged.append(it)
            # 붙인 뒤 음가가 어색하면(점음표 아님) 그대로 둔다 — 표기용 길이일 뿐 소리는 그대로
            items = merged
            if not items:
                items = [[1, 0, 16, 0, 0, 0, 0]]
            bars.append(items)
        score["parts"][pid] = {"clef": clef, "fifths": FIFTHS[pid], "mid": mid, "bars": bars}
    out = os.path.join(ROOT, "score.js")
    js = ("/* 보기 대령 행진곡 파트보 데이터 — tools/make_score.py 로 생성 */\n"
          "window.BOGEY_SCORE = " + json.dumps(score, ensure_ascii=False, separators=(",", ":")) + ";\n")
    open(out, "w").write(js)
    print("wrote", out, os.path.getsize(out), "bytes")
    if warn:
        print("pitch/transposition mismatches:", len(warn), warn[:8])
    if problems:
        print("note count mismatch:", len(problems), problems[:8])
    for pid in PARTS:
        n = sum(1 for b in score["parts"][pid]["bars"] for it in b if it[0] == 0)
        r = sum(1 for b in score["parts"][pid]["bars"] for it in b if it[0] == 1)
        print("  %-5s notes %4d rests %4d" % (pid, n, r))


if __name__ == "__main__":
    main()
