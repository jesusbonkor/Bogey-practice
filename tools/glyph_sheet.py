#!/usr/bin/env python3
"""한 마디씩 크게 그려 보는 표기 시험지 (마디별 파일).

usage: python3 tools/glyph_sheet.py <접두사> [마디번호(1부터)|all]
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import serve_bogey
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "shots")

BARS = [
    # 1) 기둥 방향: 위/아래 홑음(4분)
    [[0, 0, 4, 1, 0, 0, 0], [0, 4, 4, 5, 0, 0, 0], [0, 8, 4, -1, 0, 0, 0],
     [0, 12, 4, -5, 0, 0, 0]],
    # 2) 8분 홑음(깃발) 위/아래 + 4분 쉼표
    [[0, 0, 2, 4, 0, 0, 0], [0, 2, 2, -4, 0, 0, 0], [1, 4, 4, 0, 0, 0, 0],
     [0, 8, 2, 6, 0, 0, 0], [0, 10, 2, -6, 0, 0, 0], [0, 12, 2, 2, 0, 0, 0],
     [0, 14, 2, 3, 0, 0, 0]],
    # 3) 16분 빔 위/아래, 점8분
    [[0, 0, 1, 5, 0, 0, 0], [0, 1, 1, 6, 0, 0, 0], [0, 2, 1, 5, 0, 0, 0],
     [0, 3, 1, 4, 0, 0, 0], [0, 4, 3, -2, 0, 0, 0], [0, 7, 1, -3, 0, 0, 0],
     [0, 8, 1, -5, 0, 0, 0], [0, 9, 1, -6, 0, 0, 0], [0, 10, 1, -5, 0, 0, 0],
     [0, 11, 1, -4, 0, 0, 0], [0, 12, 4, 0, 0, 0, 0]],
    # 4) 2분쉼표·온쉼표
    [[1, 0, 8, 0, 0, 0, 0], [1, 8, 8, 0, 0, 0, 0]],
    # 5) 임시표·점·스타카토·붙임줄
    [[0, 0, 2, 3, 2, 0, 1], [0, 2, 2, 3, 0, 0, 0], [0, 4, 2, 1, 0, 1, 0],
     [0, 6, 2, 1, 0, 1, 0], [0, 8, 4, -3, 3, 0, 0], [0, 12, 3, 4, 0, 0, 0],
     [0, 15, 1, 6, 0, 0, 0]],
    # 6) 8분 빔(기둥 위·아래) 한 박씩
    [[0, 0, 2, -2, 0, 0, 0], [0, 2, 2, -4, 0, 0, 0], [0, 4, 2, 4, 0, 0, 0],
     [0, 6, 2, 6, 0, 0, 0], [0, 8, 2, 0, 0, 0, 0], [0, 10, 2, -3, 0, 0, 0],
     [0, 12, 2, 3, 0, 0, 0], [0, 14, 2, 1, 0, 0, 0]],
    # 7) 온음표
    [[0, 0, 16, 4, 0, 0, 0]],
    # 8) 홑 8분·16분 깃발이 기둥 끝에 제대로 붙는지
    [[0, 0, 2, 4, 0, 0, 0], [1, 2, 2, 0, 0, 0, 0], [0, 4, 2, -4, 0, 0, 0],
     [1, 6, 2, 0, 0, 0, 0], [0, 8, 1, 3, 0, 0, 0], [1, 9, 3, 0, 0, 0, 0],
     [0, 12, 2, -1, 0, 0, 0], [1, 14, 2, 0, 0, 0, 0]],
]


def main():
    prefix = sys.argv[1] if len(sys.argv) > 1 else "sheet"
    which = sys.argv[2] if len(sys.argv) > 2 else "all"
    idxs = range(len(BARS)) if which == "all" else [int(which) - 1]
    port = 8837
    serve_bogey.start(port)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1000, "height": 600}, device_scale_factor=3)
        pg.goto("http://127.0.0.1:%d/index.html" % port, wait_until="load")
        pg.wait_for_timeout(400)
        for i in idxs:
            pg.evaluate("""(oneBar) => {
                document.body.innerHTML = '<style>.barhl{fill:none!important}.barhl.on{fill:#f3e2b0!important}</style>' +
                    '<div id="probe" style="width:960px;background:#fffef8;color:#1b2350"></div>';
                const geo = window.BOGEY_STAFF.layout({width: 940, height: 210, bars: [oneBar], clef: 'G', fifths: 0,
                                                       marks: [], dyn: {}, repeatStarts: [], repeatEnds: [], endings: [],
                                                       bps: 1, slots: 1});
                document.getElementById('probe').innerHTML = geo.svg;
            }""", BARS[i])
            pg.wait_for_timeout(150)
            pg.locator("#probe").screenshot(path=os.path.join(OUT, "%s-bar%d.png" % (prefix, i + 1)))
        b.close()
    print("saved", prefix)


if __name__ == "__main__":
    main()
