"""Bygger webbversionen (för mobil/surfplatta) av tillägget till dist/web/.

Webbversionen är samma app som tilläggets sidopanel, utan det som kräver
webbläsartillägg (läsa annonsen på sidan automatiskt). Annonser klistras in.

    python tools/build_web.py
"""

import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "extension"
OUT = ROOT / "dist" / "web"
FILES = ["app.css", "app.js", "store.js", "adsource.js", "engine/engine.js", "engine/data.js",
         "lib/pdfjs/pdf.min.mjs", "lib/pdfjs/pdf.worker.min.mjs", "lib/pdfjs/LICENSE", "icons/icon32.png"]


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    for f in FILES:
        (OUT / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SRC / f, OUT / f)
    # Publiceringen tillåter inga råa kontrolltecken; i pdf.js står de i strängar,
    # där \xNN-escape betyder exakt samma sak.
    for f in OUT.rglob("*.mjs"):
        b = f.read_bytes()
        fixed = bytes(b2 for ch in b for b2 in (f"\\x{ch:02x}".encode() if ch < 32 and ch not in (9, 10, 13) else bytes([ch])))
        if fixed != b:
            f.write_bytes(fixed)
    html = (SRC / "app.html").read_text(encoding="utf-8")
    body = re.search(r"<body>(.*)</body>", html, re.S).group(1)
    head = (
        "<title>Jobbmatchning</title>\n"
        '<meta name="claude:viewport-fit-sides" content="cover">\n'
        '<link rel="stylesheet" href="app.css">\n'
        '<script type="module" src="app.js"></script>\n'
    )
    (OUT / "index.html").write_text(head + body.strip() + "\n", encoding="utf-8")
    print(f"Byggde {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
