"""Bygger Claude-skillen och kör dess skript som Claude skulle göra."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_skill_script_runs_from_built_bundle(tmp_path):
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_skill.py")], check=True, capture_output=True)
    script = ROOT / "dist" / "skill" / "jobbmatchning" / "scripts" / "match.py"
    proc = subprocess.run(
        [sys.executable, "-I", str(script), "--cv", str(ROOT / "exempel" / "cv.md"),
         "--ad", str(ROOT / "exempel" / "annonser" / "platsbanken_ekonomiassistent.txt"),
         "--titlar", "Dataanalytiker", "--ar", "5", "--json"],
        check=True, capture_output=True, text=True, cwd=tmp_path,
    )
    data = json.loads(proc.stdout)
    ad = data["annonser"][0]
    assert ad["foretag"] == "Bygg & Fastighet i Norrland AB"
    assert "B-körkort" in ad["saknade_krav"]
    assert ad["fakta"]["Sista ansökningsdag"] == "2026-12-15"
    assert ad["fakta"]["Körkort"] == "Krav"


def test_skill_frontmatter():
    text = (ROOT / "claude-skill" / "jobbmatchning" / "SKILL.md").read_text(encoding="utf-8")
    front = text.split("---")[1]
    assert "name: jobbmatchning" in front
    desc = front.split("description:", 1)[1].strip()
    assert len(desc) <= 1024 and "<" not in desc and ">" not in desc
