#!/usr/bin/env python3
"""Matchar en eller flera jobbannonser mot ett CV och skriver ut analysen.

Används av skillen "jobbmatchning". Kräver bara Python 3.11+ (PDF-CV kräver pypdf,
Word-CV kräver python-docx – annars: spara CV:t som text först).

Exempel:
    python match.py --cv cv.pdf --ad annons.txt
    python match.py --cv cv.txt --ad a1.txt a2.txt --titlar "Dataanalytiker, Data Analyst" --orter Stockholm --ar 5
    cat annons.txt | python match.py --cv cv.txt --json

En annonsfil kan innehålla flera annonser åtskilda av en rad med bara ---.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from jobbmatchning.analys import extract_traits, normalize_trait_list  # noqa: E402
from jobbmatchning.matcher import classify_ad_skills, match_ads  # noqa: E402
from jobbmatchning.models import Profile  # noqa: E402
from jobbmatchning.profile import read_document  # noqa: E402
from jobbmatchning.skills import canonical, extract_skills  # noqa: E402
from jobbmatchning.sources.linkedin import parse_ad_text  # noqa: E402


def split_list(value: str | None) -> list[str]:
    return [v.strip() for v in re.split(r"[,;\n]", value or "") if v.strip()]


def build_profile(args) -> tuple[Profile, dict[str, list[str]]]:
    if args.cv:
        cv_text = read_document(args.cv)
    elif args.cv_text:
        cv_text = args.cv_text
    else:
        sys.exit("Ange --cv FIL eller --cv-text TEXT")
    extra: dict[str, list[str]] = {}
    skills = {s: 1.0 for s in extract_skills(cv_text)}
    for raw in split_list(args.extra) + split_list(args.viktiga):
        name = canonical(raw, extra)
        if name not in extract_skills(name, extra) and name not in extra:
            extra[name] = [name.lower()]
        skills.setdefault(name, 1.0)
    for raw in split_list(args.viktiga):
        skills[canonical(raw, extra)] = 2.0
    traits_in = split_list(args.egenskaper)
    profile = Profile(
        cv_text=cv_text,
        skills=skills,
        desired_titles=split_list(args.titlar),
        locations=split_list(args.orter),
        remote_ok=not args.ej_distans,
        years_experience=args.ar,
        traits=normalize_trait_list(traits_in) if traits_in else extract_traits(cv_text),
        exclude_keywords=split_list(args.uteslut),
    )
    return profile, extra


def load_ads(paths: list[str]) -> list:
    texts = [Path(p).read_text(encoding="utf-8", errors="replace") for p in paths] if paths else [sys.stdin.read()]
    ads = []
    for text in texts:
        for chunk in re.split(r"^\s*-{3,}\s*$", text, flags=re.MULTILINE):
            ad = parse_ad_text(chunk, source="inklistrad") if chunk.strip() else None
            if ad:
                ads.append(ad)
    return ads


def result_dict(r, extra) -> dict:
    req, merit, other = classify_ad_skills(r.ad, extra)
    a = r.ad
    return {
        "titel": a.title, "foretag": a.company, "ort": a.location, "arbetsplats": a.workplace_type, "url": a.url,
        "nyckelordspoang": r.score,
        "delpoang": {"kompetens": round(r.skill_score * 100), "textlikhet": round(r.text_score * 100),
                     "titel": round(r.title_score * 100), "ort": round(r.location_score * 100)},
        "krav": sorted(req), "meriterande": sorted(merit), "ovriga_kompetenser": sorted(other),
        "du_matchar": r.matched_skills, "saknade_krav": r.missing_required, "saknade_ovriga": r.missing_other,
        "fakta": dict(r.analysis.facts()) if r.analysis else {},
        "arbetsuppgifter": r.analysis.tasks if r.analysis else [],
        "skal": r.reasons, "varningar": r.warnings, "tips": r.tips,
    }


def to_markdown(profile: Profile, rows: list[dict]) -> str:
    out = [f"CV: {len(profile.cv_text)} tecken · kompetenser i CV/profil: {', '.join(sorted(profile.skills)) or '–'}",
           f"Egenskaper i CV/profil: {', '.join(profile.traits) or '–'}", ""]
    for d in rows:
        out.append(f"## {d['titel']} – {d['foretag'] or 'okänt företag'} ({d['ort'] or 'ort okänd'})")
        out.append(f"Nyckelordspoäng: {d['nyckelordspoang']}/100 · " + ", ".join(f"{k} {v}" for k, v in d["delpoang"].items()))
        for label, key in [("Krav", "krav"), ("Meriterande", "meriterande"), ("Övriga", "ovriga_kompetenser"),
                           ("Du matchar", "du_matchar"), ("Saknade krav", "saknade_krav"), ("Saknade övriga", "saknade_ovriga")]:
            out.append(f"- {label}: {', '.join(d[key]) or '–'}")
        for k, v in d["fakta"].items():
            out.append(f"- {k}: {v}")
        if d["arbetsuppgifter"]:
            out.append("- Arbetsuppgifter: " + " | ".join(d["arbetsuppgifter"]))
        for w in d["varningar"]:
            out.append(f"- ! {w}")
        out.append("")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cv", help="CV-fil (.pdf, .docx, .txt, .md)")
    ap.add_argument("--cv-text", help="CV som text (i stället för --cv)")
    ap.add_argument("--ad", nargs="*", default=[], help="Annonsfil(er); utelämna för att läsa från stdin")
    ap.add_argument("--titlar", help="Önskade titlar, kommaseparerade")
    ap.add_argument("--orter", help="Orter, kommaseparerade")
    ap.add_argument("--ar", type=float, help="År av relevant erfarenhet")
    ap.add_argument("--egenskaper", help="Personliga egenskaper, kommaseparerade")
    ap.add_argument("--viktiga", help="Viktigaste kompetenser (väger tyngre)")
    ap.add_argument("--extra", help="Kompetenser som inte står i CV:t men som personen har")
    ap.add_argument("--uteslut", help="Ord som ger avdrag (t.ex. provision)")
    ap.add_argument("--ej-distans", action="store_true", help="Distans/hybrid är inte ett plus")
    ap.add_argument("--json", action="store_true", help="Skriv JSON i stället för text")
    args = ap.parse_args()

    profile, extra = build_profile(args)
    ads = load_ads(args.ad)
    if not ads:
        sys.exit("Hittade ingen annonstext.")
    rows = [result_dict(r, extra) for r in match_ads(profile, ads, extra)]
    if args.json:
        print(json.dumps({"cv_kompetenser": sorted(profile.skills), "cv_egenskaper": profile.traits, "annonser": rows},
                         ensure_ascii=False, indent=1))
    else:
        print(to_markdown(profile, rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
