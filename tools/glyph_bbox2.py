import json, os
from playwright.sync_api import sync_playwright
CHROME = "/workspace/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    pg = b.new_page()
    pg.goto("about:blank")
    pg.add_script_tag(path=os.path.join(ROOT, "glyphs.js"))
    res = pg.evaluate("""() => {
      const ns='http://www.w3.org/2000/svg';
      const svg=document.createElementNS(ns,'svg'); svg.setAttribute('width',500); svg.setAttribute('height',500);
      document.body.appendChild(svg);
      const out={};
      for (const k in window.BOGEY_GLYPHS) {
        const g=document.createElementNS(ns,'g');
        g.setAttribute('transform','translate(100,300) scale(0.001,-0.001)');
        const path=document.createElementNS(ns,'path'); path.setAttribute('d', window.BOGEY_GLYPHS[k]);
        g.appendChild(path); svg.appendChild(g);
        const bb=path.getBBox();
        out[k]=[+(bb.x*0.001).toFixed(3), +(bb.y*0.001).toFixed(3), +(bb.width*0.001).toFixed(3), +(bb.height*0.001).toFixed(3)];
        svg.removeChild(g);
      }
      return out;
    }""")
    print(json.dumps(res, indent=1))
    b.close()
