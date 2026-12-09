import base64, pathlib
from playwright.sync_api import sync_playwright
from PIL import Image

HERE = pathlib.Path(__file__).parent
FONT = pathlib.Path("/workspace/.local/share/fonts/PretendardVariable.ttf")
IMG = HERE / "promo-bg-square.png"
OUT = HERE / "og-full.png"
FINAL = pathlib.Path("/workspace/work/bogey-practice-web/og-promo.png")
ALSO = pathlib.Path("/workspace/downloads/bogey-practice-og-1200x630.png")

W, H = 1200, 630

html = (HERE / "og.html").read_text(encoding="utf-8")
font_b64 = base64.b64encode(FONT.read_bytes()).decode()
img_b64 = base64.b64encode(IMG.read_bytes()).decode()
html = html.replace("__FONT__", "data:font/ttf;base64," + font_b64)
html = html.replace("__IMG__", "data:image/png;base64," + img_b64)

page_path = HERE / "og.build.html"
page_path.write_text(html, encoding="utf-8")

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=2)
    pg = ctx.new_page()
    pg.goto(page_path.as_uri())
    pg.wait_for_timeout(300)
    pg.evaluate("async () => { await document.fonts.ready; }")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT), clip={"x": 0, "y": 0, "width": W, "height": H})
    # report any element that overflows the stage bounds
    over = pg.evaluate("""() => {
      const st = document.querySelector('.stage').getBoundingClientRect();
      const out = [];
      document.querySelectorAll(".rule,h1,.sub,.cta,.foot").forEach(el => {
        const r = el.getBoundingClientRect();
        out.push({sel: el.className || el.tagName, left: Math.round(r.left), right: Math.round(r.right),
                  top: Math.round(r.top), bottom: Math.round(r.bottom)});
      });
      return {stage: {w: st.width, h: st.height}, out};
    }""")
    print(over)
    b.close()

im = Image.open(OUT).convert("RGB")
print("shot", im.size)
im = im.resize((W, H), Image.LANCZOS)
FINAL.parent.mkdir(parents=True, exist_ok=True)
im.save(FINAL, "PNG", optimize=True)
ALSO.parent.mkdir(parents=True, exist_ok=True)
im.save(ALSO, "PNG", optimize=True)
print("saved", FINAL, FINAL.stat().st_size, "|", ALSO, ALSO.stat().st_size)
