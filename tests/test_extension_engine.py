"""Säkerställer att webbläsartilläggets JS-motor ger samma resultat som Python-motorn."""

import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

from jobbmatchning.analys import detect_language, required_years
from jobbmatchning.matcher import match_ads
from jobbmatchning.profile import load_profile
from jobbmatchning.sources import linkedin

ROOT = Path(__file__).resolve().parent.parent
EXEMPEL = ROOT / "exempel"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js saknas")

YEAR_SENTENCES = [
    "Du har minst två års erfarenhet av redovisning",
    "Vi söker dig med 3-5 års relevant erfarenhet",
    "ett par års arbetslivserfarenhet",
    "at least five years of experience",
    "8+ years of experience in data engineering",
]
LANG_SENTENCES = [
    "Vi söker dig som har erfarenhet av redovisning och är noggrann.",
    "We are looking for an engineer with experience in data.",
    "Data Analyst",
]


def _chunks() -> list[str]:
    chunks = []
    for p in sorted((EXEMPEL / "annonser").glob("*.txt")):
        chunks += [c for c in re.split(r"^\s*-{3,}\s*$", p.read_text(encoding="utf-8"), flags=re.MULTILINE) if c.strip()]
    return chunks


@pytest.fixture(scope="module")
def both():
    profile, extra = load_profile(EXEMPEL / "profil.toml")
    ads = linkedin.load_path(EXEMPEL / "annonser")
    cfg = tomllib.loads((EXEMPEL / "profil.toml").read_text(encoding="utf-8"))
    settings = {
        "cvText": profile.cv_text,
        "titles": cfg["profil"]["onskade_titlar"],
        "locations": cfg["profil"]["orter"],
        "years": cfg["profil"]["erfarenhet_ar"],
        "traits": cfg["profil"]["egenskaper"],
        "extra": cfg["kompetenser"]["extra"],
        "important": cfg["kompetenser"]["viktiga"],
        "ignore": cfg["kompetenser"]["ignorera"],
        "synonyms": cfg["kompetenser"]["synonymer"],
        "exclude": cfg["filter"]["uteslut"],
    }
    payload = {
        "texts": _chunks(),
        "ads": [ad.__dict__ for ad in ads],
        "profile": {
            "name": profile.name, "cv_text": profile.cv_text, "skills": profile.skills,
            "desired_titles": profile.desired_titles, "locations": profile.locations, "remote_ok": profile.remote_ok,
            "years_experience": profile.years_experience, "traits": profile.traits,
            "exclude_keywords": profile.exclude_keywords, "extra_lexicon": extra,
        },
        "settings": settings,
        "yearSentences": YEAR_SENTENCES,
        "langSentences": LANG_SENTENCES,
    }
    proc = subprocess.run([NODE, str(ROOT / "tests" / "js" / "crosscheck.mjs")], input=json.dumps(payload),
                          capture_output=True, text=True, check=True, cwd=ROOT)
    return profile, extra, ads, json.loads(proc.stdout)


def test_generated_data_is_up_to_date():
    """extension/engine/data.js måste vara genererad från aktuell Python-kod."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("export_engine_data", ROOT / "tools" / "export_engine_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    current = (ROOT / "extension" / "engine" / "data.js").read_text(encoding="utf-8")
    expected = json.dumps(mod.build(), ensure_ascii=False, indent=1)
    assert expected in current, "Kör: python tools/export_engine_data.py"


def test_parse_matches_python(both):
    _, _, _, js = both
    py = [linkedin.parse_ad_text(c) for c in _chunks()]
    for p, j in zip(py, js["parsed"], strict=True):
        assert j == {"title": p.title, "company": p.company, "location": p.location,
                     "workplace_type": p.workplace_type, "url": p.url, "published": p.published,
                     "description": p.description}


def test_match_results_match_python(both):
    profile, extra, ads, js = both
    from jobbmatchning.matcher import classify_ad_skills
    py = {r.ad.id: r for r in match_ads(profile, ads, extra)}
    assert len(js["results"]) == len(py)
    for j in js["results"]:
        r = py[j["id"]]
        req, merit, other = classify_ad_skills(r.ad, extra)
        assert (j["required"], j["merit"], j["other"]) == (sorted(req), sorted(merit), sorted(other)), r.ad.title
        assert abs(j["score"] - r.score) <= 1, r.ad.title
        assert j["title_score"] == pytest.approx(r.title_score), r.ad.title
        assert j["text_score"] == pytest.approx(r.text_score), r.ad.title
        assert j["matched"] == r.matched_skills
        assert j["missing_required"] == r.missing_required
        assert j["missing_other"] == r.missing_other
        assert j["reasons"] == r.reasons
        assert j["warnings"] == r.warnings
        assert j["tips"] == r.tips
        assert [tuple(f) for f in j["facts"]] == r.analysis.facts()
        assert j["tasks"] == r.analysis.tasks


def test_profile_building_matches_python(both):
    profile, extra, _, js = both
    assert js["profileFromSettings"]["skills"] == profile.skills
    assert js["profileFromSettings"]["traits"] == profile.traits
    assert js["profileFromSettings"]["extra"] == extra


def test_years_and_language(both):
    *_, js = both
    for s in YEAR_SENTENCES:
        assert js["years"][s] == required_years(s), s
    for s in LANG_SENTENCES:
        assert js["langs"][s] == detect_language(s), s
