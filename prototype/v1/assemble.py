"""Builds the two HTML files from template.html + data.json.

  artifact.html : page fragment (no <html>/<head>/<body>), the exact file published as the Claude artifact
  index.html    : the same page wrapped as a full document - open it directly in a browser

Usage: python -I prototype/build_data.py && python -I prototype/assemble.py
"""
from pathlib import Path

here = Path(__file__).parent
tpl = (here / "template.html").read_text()
data = (here / "data.json").read_text()
assert "</script" not in data
page = tpl.replace("__DATA__", data)
(here / "artifact.html").write_text(page)
(here / "index.html").write_text(
    '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"></head><body>\n'
    + page + "\n</body></html>\n"
)
print("wrote artifact.html and index.html", f"({len(page)/1024:.0f} KB)")
