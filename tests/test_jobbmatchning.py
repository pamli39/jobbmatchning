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
