"""Bygger Claude-skillen till dist/skill/jobbmatchning och paketerar den.

Skillens instruktioner ligger i claude-skill/jobbmatchning/; Python-motorn kopieras in
från paketet jobbmatchning/ så att det bara finns en källa.

    python tools/build_skill.py            # bygger mappen dist/skill/jobbmatchning
    python tools/build_skill.py --zip      # och skapar dist/jobbmatchning.zip för uppladdning
"""

import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "claude-skill" / "jobbmatchning"
OUT = ROOT / "dist" / "skill" / "jobbmatchning"
ENGINE_FILES = ["__init__.py", "analys.py", "matcher.py", "models.py", "profile.py", "skills.py", "text.py",
                "sources/__init__.py", "sources/linkedin.py"]


def build() -> Path:
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(SRC, OUT, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "evals"))
    for f in ENGINE_FILES:
        dest = OUT / "scripts" / "jobbmatchning" / f
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "jobbmatchning" / f, dest)
    print(f"Byggde {OUT.relative_to(ROOT)}")
    return OUT


def make_zip(folder: Path) -> Path:
    target = ROOT / "dist" / "jobbmatchning.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file():
                z.write(p, Path("jobbmatchning") / p.relative_to(folder))
    print(f"Skapade {target.relative_to(ROOT)}")
    return target


if __name__ == "__main__":
    out = build()
    if "--zip" in sys.argv:
        make_zip(out)
