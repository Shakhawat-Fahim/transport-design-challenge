#!/usr/bin/env python3
"""Build memo/MEMO.pdf from memo/MEMO.md (US Letter, serif 11 pt, Fig. 1 embedded).

Version history
- v1.0 (2026-12-09): first version. Markdown -> HTML (python-markdown, tables) ->
  PDF with headless Chrome (Playwright). Prints the page count.
- v1.1 (2026-12-09): figure at 92% width, centred (text size unchanged).
- v1.2 (2026-12-09): headings kept with the content that follows them.
- v1.3 (2026-12-09): inline code never breaks across lines.

Run from the repo root:  python3 memo/build_pdf.py
"""
from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SRC, HTML, PDF = HERE / "MEMO.md", HERE / "MEMO.html", HERE / "MEMO.pdf"

# ---- page style (kept in one place) -------------------------------------------
CSS = """
@page { size: Letter; margin: 0.8in 0.85in; }
body { font-family: 'Liberation Serif', 'Times New Roman', serif; font-size: 11pt; line-height: 1.32; color: #111; }
h1 { font-size: 15pt; margin: 0 0 2pt; }
h1 + p { color: #555; margin-top: 0; }
h2 { font-size: 12pt; margin: 11pt 0 3pt; page-break-after: avoid; break-after: avoid; }
p, li { margin: 3pt 0; }
ul, ol { padding-left: 16pt; margin: 3pt 0; }
code { font-family: 'Liberation Mono', monospace; font-size: 9.5pt; white-space: nowrap; }
table { border-collapse: collapse; width: 100%; font-size: 9.5pt; margin: 5pt 0; page-break-inside: avoid; }
th, td { border-bottom: 0.6pt solid #bbb; padding: 2pt 4pt; text-align: left; vertical-align: top; }
th { border-bottom: 1pt solid #444; }
img { width: 92%; display: block; margin: 4pt auto 2pt; page-break-inside: avoid; }
"""
# -------------------------------------------------------------------------------

body = markdown.markdown(SRC.read_text(encoding="utf-8"), extensions=["tables"])
HTML.write_text(f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>",
                encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
    pg = b.new_page()
    pg.goto(HTML.as_uri()); pg.wait_for_load_state("load")
    pg.pdf(path=str(PDF), format="Letter", print_background=True, prefer_css_page_size=True)
    b.close()
HTML.unlink()
print(f"wrote {PDF}")
