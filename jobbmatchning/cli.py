"""Kommandoradsgränssnitt: `jobbmatch`."""

from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

from .analys import format_market, market_summary
from .matcher import classify_ad_skills, dedupe, match_ads
from .profile import load_profile
from .report import terminal_table, write_csv, write_html
from .sources import jobtech, linkedin
from .tracker import STATUSES, Tracker


def _profile_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("-p", "--profil", default="profil.toml", help="Profilfil (TOML). Standard: profil.toml")
    p.add_argument("--cv", help="CV-fil (.pdf/.docx/.txt/.md) – ersätter cv i profilfilen")


def _source_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("-a", "--annonser", nargs="+", help="Filer/mappar med sparade annonser (.txt .md .html .eml .csv)")
    p.add_argument("--af", nargs="+", metavar="SÖKORD", help="Sök även i Arbetsförmedlingens öppna API")
    p.add_argument("--ort", help="Ort för Arbetsförmedlingen-sökningen")
    p.add_argument("--antal", type=int, default=50, help="Max antal annonser per AF-sökning (standard 50)")


def cmd_profil(args) -> int:
    profile, extra = load_profile(args.profil, args.cv)
    print(f"Namn:            {profile.name or '–'}")
    print(f"CV-text:         {len(profile.cv_text)} tecken")
    print(f"Önskade titlar:  {', '.join(profile.desired_titles) or '–'}")
    print(f"Orter:           {', '.join(profile.locations) or '–'} (distans ok: {'ja' if profile.remote_ok else 'nej'})")
    print(f"Erfarenhet:      {profile.years_experience if profile.years_experience is not None else '–'} år")
    print(f"Egenskaper:      {', '.join(profile.traits) or '–'}")
    print(f"Uteslut:         {', '.join(profile.exclude_keywords) or '–'}")
    print(f"\nKompetenser ({len(profile.skills)}):")
    for s, w in sorted(profile.skills.items(), key=lambda x: (-x[1], x[0])):
        print(f"  {'★' if w > 1 else '•'} {s}")
    print("\nTips: lägg till saknade kompetenser under [kompetenser] extra/viktiga i profilfilen.")
    return 0


def _load_ads(args) -> list:
    ads = []
    for src in args.annonser or []:
        if not Path(src).exists():
            print(f"Varning: hittar inte {src}", file=sys.stderr)
            continue
        loaded = linkedin.load_path(src)
        print(f"Läste {len(loaded)} annonser från {src}", file=sys.stderr)
        ads.extend(loaded)
    for query in args.af or []:
        try:
            found = jobtech.search(query, limit=args.antal, location=args.ort)
            print(f"Hämtade {len(found)} annonser från Arbetsförmedlingen för '{query}'", file=sys.stderr)
            ads.extend(found)
        except OSError as exc:
            print(f"Kunde inte hämta från Arbetsförmedlingen: {exc}", file=sys.stderr)

    return dedupe(ads)


def cmd_skanna(args) -> int:
    profile, extra = load_profile(args.profil, args.cv)
    ads = _load_ads(args)
    if not ads:
        print("Inga annonser att matcha. Ange --annonser MAPP och/eller --af 'sökord'.", file=sys.stderr)
        return 1

    tracker = Tracker(args.status_fil)
    results = match_ads(profile, ads, extra)
    for r in results:
        r.status = tracker.status(r.ad.id)
        tracker.remember(r.ad.id, titel=r.ad.title, foretag=r.ad.company, url=r.ad.url, poang=r.score)
    tracker.save()

    min_score = args.min if args.min is not None else profile.min_score
    shown = [r for r in results if r.score >= min_score and (args.visa_alla or r.status not in {"sokt", "nej"})]

    print(terminal_table(shown, limit=args.topp))
    if len(shown) > args.topp:
        print(f"… och {len(shown) - args.topp} till (se rapporten)")

    market = market_summary(results, {r.ad.id: r.analysis for r in results}, profile)
    if args.analys:
        print("\n" + format_market(market, profile))

    if args.html:
        write_html(shown, profile, args.html, market)
        print(f"\nHTML-rapport: {Path(args.html).resolve()}")
        if args.oppna:
            webbrowser.open(Path(args.html).resolve().as_uri())
    if args.csv:
        write_csv(shown, args.csv)
        print(f"CSV: {Path(args.csv).resolve()}")
    print("\nSök ett jobb:  jobbmatch ansok <Id>    Detaljer:  jobbmatch visa <Id> --annonser …")
    return 0


def cmd_analys(args) -> int:
    profile, extra = load_profile(args.profil, args.cv)
    ads = _load_ads(args)
    if not ads:
        print("Inga annonser att analysera.", file=sys.stderr)
        return 1
    results = match_ads(profile, ads, extra)
    print(format_market(market_summary(results, {r.ad.id: r.analysis for r in results}, profile), profile))
    return 0


def cmd_visa(args) -> int:
    profile, extra = load_profile(args.profil, args.cv)
    ads = [a for src in args.annonser for a in linkedin.load_path(src)]
    ad = next((a for a in ads if a.id == args.id), None)
    if ad is None:
        print(f"Hittade ingen annons med id {args.id}", file=sys.stderr)
        return 1
    r = match_ads(profile, dedupe(ads), extra)
    r = next(x for x in r if x.ad.id == args.id)
    req, merit, other = classify_ad_skills(ad, extra)
    print(f"{ad.title} – {ad.company} ({ad.location})\n{ad.url}\n")
    print(f"Poäng: {r.score}  (kompetens {r.skill_score:.0%}, text {r.text_score:.0%}, "
          f"titel {r.title_score:.0%}, ort {r.location_score:.0%})")
    print(f"Krav:         {', '.join(sorted(req)) or '–'}")
    print(f"Meriterande:  {', '.join(sorted(merit)) or '–'}")
    print(f"Övrigt:       {', '.join(sorted(other)) or '–'}")
    print(f"Du matchar:   {', '.join(r.matched_skills) or '–'}")
    for line in r.reasons:
        print(f"  + {line}")
    for line in r.warnings:
        print(f"  ! {line}")
    if r.analysis:
        print("\nAnnonsanalys:")
        for k, v in r.analysis.facts():
            print(f"  {k + ':':<23} {v}")
        if r.analysis.tasks:
            print("  Arbetsuppgifter:")
            for t in r.analysis.tasks:
                print(f"    – {t}")
    if r.tips:
        print("\nTips inför ansökan:")
        for t in r.tips:
            print(f"  → {t}")
    return 0


def cmd_ansok(args) -> int:
    tracker = Tracker(args.status_fil)
    entry = tracker.data.get(args.id)
    if not entry:
        print(f"Okänt id {args.id}. Kör `jobbmatch skanna` först.", file=sys.stderr)
        return 1
    url = entry.get("url")
    print(f"{entry.get('titel', '')} – {entry.get('foretag', '')}")
    if url:
        print(f"Öppnar {url}")
        if not args.ingen_webblasare:
            webbrowser.open(url)
    tracker.set(args.id, "sokt")
    print("Markerad som Sökt.")
    return 0


def cmd_status(args) -> int:
    tracker = Tracker(args.status_fil)
    if args.id:
        tracker.set(args.id, args.status)
        print(f"{args.id}: {STATUSES[args.status]}")
        return 0
    rows = [(k, v) for k, v in tracker.data.items() if v.get("status", "ny") != "ny"]
    if not rows:
        print("Inga sparade/sökta annonser ännu.")
    for k, v in sorted(rows, key=lambda x: x[1].get("datum", ""), reverse=True):
        print(f"{STATUSES.get(v['status'], v['status']):<11} {v.get('datum', ''):<11} {v.get('titel', '')[:40]:<40} "
              f"{v.get('foretag', '')[:22]:<22} {k}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="jobbmatch", description="Skanna jobbannonser och matcha dem mot ditt CV.")
    ap.add_argument("--status-fil", default=".jobbmatchning/status.json", help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("profil", help="Visa vilka kompetenser som hittas i ditt CV")
    _profile_args(p)
    p.set_defaults(func=cmd_profil)

    p = sub.add_parser("skanna", help="Skanna annonser och rangordna dem mot din profil")
    _profile_args(p)
    _source_args(p)
    p.add_argument("--min", type=int, help="Visa bara annonser med minst denna poäng")
    p.add_argument("--topp", type=int, default=20, help="Antal rader i terminalen (standard 20)")
    p.add_argument("--html", default="rapport.html", help="HTML-rapport (standard rapport.html, '' = ingen)")
    p.add_argument("--csv", help="Skriv även CSV-fil")
    p.add_argument("--oppna", action="store_true", help="Öppna HTML-rapporten i webbläsaren")
    p.add_argument("--visa-alla", action="store_true", help="Visa även annonser du redan sökt/avfärdat")
    p.add_argument("--analys", action="store_true", help="Skriv även ut marknadsanalys i terminalen")
    p.set_defaults(func=cmd_skanna)

    p = sub.add_parser("analys", help="Marknadsanalys: mest efterfrågade kompetenser och dina luckor")
    _profile_args(p)
    _source_args(p)
    p.set_defaults(func=cmd_analys)

    p = sub.add_parser("visa", help="Visa detaljerad matchning för en annons")
    _profile_args(p)
    p.add_argument("id")
    p.add_argument("-a", "--annonser", nargs="+", required=True)
    p.set_defaults(func=cmd_visa)

    p = sub.add_parser("ansok", help="Öppna annonsen för att söka och markera den som sökt")
    p.add_argument("id")
    p.add_argument("--ingen-webblasare", action="store_true", help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_ansok)

    p = sub.add_parser("status", help="Sätt eller lista status (ny, sparad, sokt, intervju, nej)")
    p.add_argument("id", nargs="?")
    p.add_argument("status", nargs="?", choices=list(STATUSES), default="sparad")
    p.set_defaults(func=cmd_status)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
