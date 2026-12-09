import base64, pathlib, sys
from playwright.sync_api import sync_playwright
from PIL import Image

HERE = pathlib.Path(__file__).parent
FONT = pathlib.Path("/workspace/.local/share/fonts/PretendardVariable.ttf")
IMG = HERE / "promo-bg-square.png"
OUT = HERE / "poster-full.png"
FINAL = pathlib.Path("/workspace/downloads/bogey-practice-kakao-promo.png")

html = (HERE / "poster.html").read_text(encoding="utf-8")
font_b64 = base64.b64encode(FONT.read_bytes()).decode()
img_b64 = base64.b64encode(IMG.read_bytes()).decode()
html = html.replace("__FONT__", "data:font/ttf;base64," + font_b64)
html = html.replace("__IMG__", "data:image/png;base64," + img_b64)

page_path = HERE / "poster.build.html"
page_path.write_text(html, encoding="utf-8")

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1080, "height": 1080}, device_scale_factor=2)
    pg = ctx.new_page()
    pg.goto(page_path.as_uri())
    pg.wait_for_timeout(300)
    pg.evaluate("async () => { await document.fonts.ready; }")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT), clip={"x": 0, "y": 0, "width": 1080, "height": 1080})
    b.close()

im = Image.open(OUT).convert("RGB")
print("shot", im.size)
im = im.resize((1080, 1080), Image.LANCZOS)
FINAL.parent.mkdir(parents=True, exist_ok=True)
im.save(FINAL, "PNG", optimize=True)
print("saved", FINAL, FINAL.stat().st_size)
