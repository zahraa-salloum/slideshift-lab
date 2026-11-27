"""Frames of a finished chapter's player page: the end of every beat, and a contact sheet of them."""
import io
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

run, chapter = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1
html = Path(rf"c:\Users\cis\Desktop\Project-Agentic\slideshift-backend\data\runs\{run}\chapters\ch{chapter:02d}\video.html").read_text(encoding="utf-8")
out = Path(__file__).parent / f"sheet_{run}"
out.mkdir(exist_ok=True)
shots = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": 1600, "height": 960})
    page.set_content(html, wait_until="load")
    page.evaluate("() => { const c = document.getElementById('cover'); if (c) c.hidden = true; }")
    ids = page.evaluate("() => BEATS.map(b => b.id)")
    for i, beat in enumerate(ids):
        if not beat.startswith("b"):
            continue
        page.evaluate("(i) => { seek(i, false); }", i)
        end = page.evaluate("() => P.end")
        for share in (0.5, 0.98):
            page.evaluate("(t) => { P.t = t; evalTo(t); }", end * share)
            png = page.screenshot(clip={"x": 0, "y": 0, "width": 1600, "height": 900}, animations="disabled")
            shots.append(Image.open(io.BytesIO(png)).convert("RGB").resize((400, 225)))
    browser.close()
cols = 4
sheet = Image.new("RGB", (cols * 400 + (cols + 1) * 6, ((len(shots) + cols - 1) // cols) * 231 + 6), "white")
for n, shot in enumerate(shots):
    sheet.paste(shot, (6 + (n % cols) * 406, 6 + (n // cols) * 231))
sheet.save(out / "sheet.png")
print(len(shots), "frames ->", out / "sheet.png")
