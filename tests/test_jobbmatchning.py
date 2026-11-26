from pathlib import Path

import pytest

from jobbmatchning.cli import main
from jobbmatchning.matcher import classify_ad_skills, dedupe, match_ads
from jobbmatchning.models import JobAd, Profile
from jobbmatchning.profile import load_profile
from jobbmatchning.skills import extract_skills
from jobbmatchning.sources import jobtech, linkedin
from jobbmatchning.tracker import Tracker

EXEMPEL = Path(__file__).resolve().parent.parent / "exempel"


def test_extract_skills_handles_swedish_compounds_and_symbols():
    found = extract_skills("Pythonutvecklare med SQL-kunskaper, C# och C++. Lön enligt avtal. Excellent team.")
    assert {"Python", "SQL", "C#", "C++"} <= found
    assert "Excel" not in found  # "Excellent" ska inte ge Excel
    assert "Löneadministration" not in found  # "Lön" i annonsfloskel


def test_parse_linkedin_copied_page():
    ad = linkedin.load_path(EXEMPEL / "annonser" / "linkedin_dataanalytiker.txt")[0]
    assert ad.title == "Dataanalytiker till växande e-handelsbolag"
    assert ad.company == "Nordisk Handel AB"
    assert ad.location.startswith("Stockholm")
    assert ad.workplace_type == "Hybrid"
    assert ad.id == "li-3912345678"


def test_parse_multiple_ads_with_metadata():
    ads = linkedin.load_path(EXEMPEL / "annonser" / "linkedin_flera.txt")
    assert [a.company for a in ads] == ["Fintech Partners", "Kontorsgruppen", "Region Uppsala"]
    assert ads[0].id == "li-3998877665"


def test_parse_alert_email():
    ads = linkedin.load_path(EXEMPEL / "annonser" / "linkedin_jobbmejl.eml")
    assert [a.title for a in ads] == ["Data Analyst", "Sjuksköterska till akutmottagning", "Analytics Engineer"]
    assert ads[0].company == "Spotify"
    assert all(a.title_only for a in ads)
    assert ads[2].url == "https://www.linkedin.com/jobs/view/4055566677/"


def test_required_vs_merit_classification():
    ad = JobAd(title="Utvecklare", description="Krav\n- Java\n- SQL\nMeriterande\n- Kubernetes\nVi erbjuder\nGit-utbildning")
    req, merit, other = classify_ad_skills(ad)
    assert req == {"Java", "SQL"}
    assert merit == {"Kubernetes"}
    assert other == {"Git"}


def test_matching_ranks_relevant_ads_first():
    profile, extra = load_profile(EXEMPEL / "profil.toml")
    ads = dedupe(linkedin.load_path(EXEMPEL / "annonser"))
    results = match_ads(profile, ads, extra)
    titles = [r.ad.title for r in results]
    assert titles.index("BI-utvecklare") < titles.index("Senior Data Engineer")
    assert results[-1].ad.company == "Kontorsgruppen"  # utesluten ("provision") + fel profil
    senior = next(r for r in results if r.ad.title == "Senior Data Engineer")
    assert any("8 års erfarenhet" in w for w in senior.warnings)
    assert "Scala" in senior.missing_required


def test_dedupe_keeps_most_complete():
    short = JobAd(title="Data Analyst", company="X", url="https://www.linkedin.com/jobs/view/1234567/", title_only=True)
    full = JobAd(title="Data Analyst", company="X", description="Lång text om SQL", url="https://linkedin.com/jobs/view/1234567")
    assert dedupe([short, full]) == [full]


def test_jobtech_hit_mapping():
    hit = {
        "id": "29999999",
        "headline": "Dataanalytiker",
        "employer": {"name": "Myndigheten"},
        "workplace_address": {"municipality": "Solna"},
        "description": {"text": "Du arbetar med SQL och Python. Distansarbete möjligt."},
        "webpage_url": "https://arbetsformedlingen.se/platsbanken/annonser/29999999",
        "publication_date": "2026-11-20T08:00:00",
    }
    ad = jobtech.ad_from_hit(hit)
    assert ad.id == "af-29999999" and ad.location == "Solna" and ad.published == "2026-11-20"
    assert ad.workplace_type


def test_title_only_ad_is_scored_on_title():
    profile = Profile(skills={"SQL": 1.0}, desired_titles=["Data Analyst"], locations=["Stockholm"])
    ads = [JobAd(title="Data Analyst", location="Stockholm", title_only=True),
           JobAd(title="Undersköterska", location="Stockholm", title_only=True)]
    r = match_ads(profile, ads)
    assert r[0].ad.title == "Data Analyst" and r[0].score > r[1].score + 20


def test_cli_scan_and_apply(tmp_path, capsys):
    status = tmp_path / "status.json"
    html = tmp_path / "r.html"
    rc = main(["--status-fil", str(status), "skanna", "-p", str(EXEMPEL / "profil.toml"),
               "-a", str(EXEMPEL / "annonser"), "--html", str(html), "--csv", str(tmp_path / "r.csv")])
    assert rc == 0
    assert "BI-utvecklare" in html.read_text(encoding="utf-8")
    rc = main(["--status-fil", str(status), "ansok", "li-4022233344", "--ingen-webblasare"])
    assert rc == 0
    assert Tracker(status).status("li-4022233344") == "sokt"
    capsys.readouterr()
    main(["--status-fil", str(status), "skanna", "-p", str(EXEMPEL / "profil.toml"),
          "-a", str(EXEMPEL / "annonser"), "--html", ""])
    assert "li-4022233344" not in capsys.readouterr().out  # sökta döljs som standard


def test_tracker_rejects_unknown_status(tmp_path):
    with pytest.raises(ValueError):
        Tracker(tmp_path / "s.json").set("x", "okänd")


# ---------------------------------------------------------------- svenska annonser & analys

from jobbmatchning.analys import analyze_ad, detect_language, required_years  # noqa: E402


def _platsbanken_ad():
    return linkedin.load_path(EXEMPEL / "annonser" / "platsbanken_ekonomiassistent.txt")[0]


def test_platsbanken_fields_are_parsed():
    ad = _platsbanken_ad()
    assert ad.company == "Bygg & Fastighet i Norrland AB"
    assert ad.location == "Umeå"
    assert ad.published == "20 november 2026"


def test_swedish_requirements_are_classified():
    req, merit, other = classify_ad_skills(_platsbanken_ad())
    # "Vi tror att du"-blocket = krav, "Det är ett krav att du har B-körkort" = krav,
    # "Erfarenhet av Visma är meriterande" = meriterande
    assert {"Redovisning", "Svenska", "Ekonomi", "B-körkort"} <= req
    assert merit == {"Ekonomisystem"}
    assert "Byggnation" not in req | merit | other  # "Bygg" i arbetsgivarens namn


def test_swedish_number_words_for_experience():
    assert required_years("Du har minst två års erfarenhet av redovisning") == 2
    assert required_years("Vi söker dig med 3-5 års relevant erfarenhet") == 3
    assert required_years("ett par års arbetslivserfarenhet") == 2
    assert required_years("at least five years of experience") == 5


def test_ad_analysis_facts():
    an = analyze_ad(_platsbanken_ad())
    assert an.language == "svenska"
    assert an.employment == ["Tillsvidare"]
    assert an.extent == "Heltid"
    assert an.deadline == "2026-12-15"
    assert an.years == 2
    assert an.languages_required == ["Svenska"]
    assert an.drivers_license == "Krav"
    assert {"Noggrann", "Strukturerad", "Självgående"} <= set(an.traits)
    assert "Högskola/eftergymnasial" in an.education
    assert an.tasks and "leverantörsreskontra" in an.tasks[0]


def test_language_detection():
    assert detect_language("Vi söker dig som har erfarenhet av redovisning och är noggrann.") == "svenska"
    assert detect_language("We are looking for an engineer with experience in data.") == "engelska"


def test_english_title_matches_swedish_title():
    profile = Profile(desired_titles=["Data Analyst"])
    r = match_ads(profile, [JobAd(title="Dataanalytiker", description="SQL"), JobAd(title="Undersköterska", description="vård")])
    assert r[0].ad.title == "Dataanalytiker" and r[0].title_score >= 0.9


def test_cli_analys_command(capsys):
    rc = main(["analys", "-p", str(EXEMPEL / "profil.toml"), "-a", str(EXEMPEL / "annonser")])
    out = capsys.readouterr().out
    assert rc == 0 and "MARKNADSANALYS" in out and "Kompetenser du oftast saknar" in out
