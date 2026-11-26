"""Matchning av annonser mot profil.

Totalpoäng (0–100) är en viktad summa av:

* Kompetensmatchning (50 %) – hur stor del av annonsens kompetenser du har,
  där krav väger tyngre än meriterande och dina "viktiga" kompetenser ger bonus.
* Textlikhet (20 %) – TF-IDF-likhet mellan CV och annonstext.
* Titelmatchning (20 %) – hur väl annonsens titel liknar dina önskade titlar.
* Ort/arbetsplats (10 %) – om orten matchar eller om jobbet är på distans.

Avdrag görs för uteslutna nyckelord och för krav på betydligt fler års
erfarenhet än du har.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from .analys import analyze_ad, application_tips
from .models import JobAd, MatchResult, Profile
from .skills import extract_skills
from .text import TfIdf, normalize, tokenize

W_SKILLS, W_TEXT, W_TITLE, W_LOCATION = 0.50, 0.20, 0.20, 0.10

REQUIRED_HEAD_RE = re.compile(
    r"(krav|kvalifikationer|vi söker dig som|vi tror att du|vi ser gärna att du|du har|du är|du som söker|"
    r"vem är du|vem söker vi|vem vi söker|din profil|din bakgrund|om dig|profil|kompetenser|erfarenheter|"
    r"bakgrund|för att lyckas|för att trivas|ska-krav|skall-krav|requirements|qualifications|must have|"
    r"what you bring|who you are|you have|about you|your profile|we.re looking for)",
    re.IGNORECASE,
)
MERIT_HEAD_RE = re.compile(
    r"(meriterande|meriterar|merit|bör-krav|börkrav|nice to have|bonus|plus om|det är ett plus|is a plus|"
    r"preferred|good to have|önskvärt|fördel|extra plus)",
    re.IGNORECASE,
)
OTHER_HEAD_RE = re.compile(
    r"^(om oss|om företaget|om arbetsplatsen|om verksamheten|about us|vi erbjuder|det här erbjuder vi|"
    r"we offer|förmåner|benefits|ansökan|övrig information|anställningsvillkor|kontakt|how to apply|"
    r"dina arbetsuppgifter|arbetsuppgifter|ansvarsområden|i rollen|responsibilities|what you.ll do|"
    r"om tjänsten|om rollen|om jobbet)\b",
    re.IGNORECASE,
)
INLINE_REQUIRED_RE = re.compile(
    r"\b(krav|kräver|kravet|måste|ska(?:ll)? ha|förutsätter|obligatorisk|required|must|mandatory)\b",
    re.IGNORECASE,
)
INLINE_MERIT_RE = re.compile(
    r"\b(meriterande|meriterar|merit|är ett plus|plus om|fördel|önskvärt|nice to have|bonus|preferred|is a plus)\b",
    re.IGNORECASE,
)
# Titeldelen som beskriver arbetsgivaren, t.ex. "Ekonomiassistent till Bygg AB"
TITLE_EMPLOYER_RE = re.compile(r"\s+(?:till|hos|på|at|for|för|med)\s+.*$", re.IGNORECASE)

# Svensk/engelsk titelöversättning, så att "Data Analyst" matchar "Dataanalytiker"
TITLE_TRANSLATIONS = {
    "analyst": "analytiker", "developer": "utvecklare", "engineer": "ingenjör", "manager": "chef",
    "project manager": "projektledare", "product owner": "produktägare", "consultant": "konsult",
    "accountant": "redovisningsekonom", "controller": "controller", "sales": "sälj", "salesperson": "säljare",
    "nurse": "sjuksköterska", "teacher": "lärare", "assistant": "assistent", "coordinator": "koordinator",
    "designer": "designer", "architect": "arkitekt", "administrator": "administratör", "economist": "ekonom",
    "specialist": "specialist", "technician": "tekniker", "recruiter": "rekryterare", "lawyer": "jurist",
    "software": "system", "data": "data", "business": "affärs", "customer service": "kundtjänst",
    "support": "support", "head of": "chef", "lead": "ledare", "senior": "senior", "junior": "junior",
}


def _title_core(title: str) -> str:
    return TITLE_EMPLOYER_RE.sub("", title)


def _title_variants(title: str) -> set[str]:
    """Titeln normaliserad, översatt till svenska och ihopskriven ("data analytiker" -> "dataanalytiker")."""
    t = normalize(_title_core(title))
    sv = t
    for en, swe in sorted(TITLE_TRANSLATIONS.items(), key=lambda x: -len(x[0])):
        sv = re.sub(rf"(?<![a-zåäö]){re.escape(en)}(?![a-zåäö])", swe, sv)
    return {t, sv, sv.replace(" ", "")}


def classify_ad_skills(ad: JobAd, extra: dict[str, list[str]] | None = None) -> tuple[set[str], set[str], set[str]]:
    """Dela upp annonsens kompetenser i (krav, meriterande, övriga).

    Rubriker ("Krav", "Vi tror att du", "Meriterande" …) styr hela blocket under dem,
    medan meningar som "Det är ett krav att du har B-körkort" eller "Erfarenhet av
    Visma är meriterande" avgör enbart sin egen mening.
    """
    required: set[str] = set()
    merit: set[str] = set()
    other: set[str] = set()
    buckets = {"required": required, "merit": merit, "other": other}
    mode = "other"
    for line in ad.description.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        is_heading = (len(stripped) < 70 and not stripped.startswith(("-", "•", "*"))
                      and not stripped.endswith(".") and not extract_skills(stripped, extra))
        if is_heading:
            if MERIT_HEAD_RE.search(stripped):
                mode = "merit"
                continue
            if OTHER_HEAD_RE.search(stripped):
                mode = "other"
                continue
            if REQUIRED_HEAD_RE.search(stripped):
                mode = "required"
                continue
        for sentence in re.split(r"(?<=[.!?;])\s+", stripped):
            found = extract_skills(sentence, extra)
            if not found:
                continue
            if INLINE_MERIT_RE.search(sentence):
                merit.update(found)
            elif INLINE_REQUIRED_RE.search(sentence):
                required.update(found)
            else:
                buckets[mode].update(found)

    required |= extract_skills(_title_core(ad.title), extra)
    merit -= required
    other -= required | merit
    if ad.title_only or not ad.description:
        other |= extract_skills(ad.full_text, extra) - required - merit
    return required, merit, other


def _title_score(ad_title: str, desired: list[str]) -> float:
    if not desired:
        return 0.5
    ad_variants = _title_variants(ad_title)
    best = 0.0
    for d in desired:
        for dv in _title_variants(d):
            d_tokens = set(tokenize(dv))
            for av in ad_variants:
                a_tokens = set(tokenize(av))
                contains = 1.0 if dv in av else 0.0
                overlap = len(d_tokens & a_tokens) / len(d_tokens) if d_tokens else 0.0
                ratio = SequenceMatcher(None, dv, av).ratio()
                # Sammansatta svenska ord: "utvecklare" i "systemutvecklare"
                partial = 0.7 if any(len(dt) >= 5 and (dt in t or t in dt) for dt in d_tokens for t in a_tokens) else 0.0
                best = max(best, contains, overlap, ratio, partial)
    return min(best, 1.0)


def _location_score(ad: JobAd, profile: Profile) -> tuple[float, str | None]:
    text = normalize(f"{ad.location} {ad.workplace_type}")
    remote = any(w in text for w in ("distans", "remote", "hybrid"))
    if profile.remote_ok and remote:
        return 1.0, "Distans/hybrid möjligt"
    if not profile.locations:
        return 0.7, None
    if not ad.location:
        return 0.6, None
    for loc in profile.locations:
        if normalize(loc) in text:
            return 1.0, f"Ort matchar ({loc})"
    return 0.2, None


def match_ads(
    profile: Profile,
    ads: list[JobAd],
    extra_lexicon: dict[str, list[str]] | None = None,
) -> list[MatchResult]:
    """Poängsätt och sortera annonser mot profilen (bäst först)."""
    if not ads:
        return []
    tfidf = TfIdf([profile.cv_text] + [a.full_text for a in ads])
    cv_vec = tfidf.vector(profile.cv_text + "\n" + " ".join(profile.skills) + " " + " ".join(profile.desired_titles))
    profile_skills = set(profile.skills)
    exclude = [normalize(x) for x in profile.exclude_keywords]

    results = []
    for ad in ads:
        required, merit, other = classify_ad_skills(ad, extra_lexicon)
        all_ad_skills = required | merit | other

        # --- Kompetenser
        def weight(s: str, base: float) -> float:
            return base * (1.5 if profile.skills.get(s, 1.0) > 1.0 else 1.0)

        total = sum(weight(s, 2.0) for s in required) + sum(weight(s, 0.75) for s in merit) + sum(weight(s, 1.0) for s in other)
        got = (
            sum(weight(s, 2.0) for s in required & profile_skills)
            + sum(weight(s, 0.75) for s in merit & profile_skills)
            + sum(weight(s, 1.0) for s in other & profile_skills)
        )
        if total:
            skill_score = got / total
            # Annonser med få identifierade kompetenser ska inte ge orimligt högt/lågt utslag
            confidence = min(1.0, len(all_ad_skills) / 4)
            skill_score = skill_score * confidence + 0.4 * (1 - confidence)
        else:
            skill_score = 0.4

        # --- Text, titel, ort
        cos = tfidf.cosine(cv_vec, tfidf.vector(ad.full_text))
        text_score = min(1.0, cos / 0.30)
        title_score = _title_score(ad.title, profile.desired_titles)
        location_score, loc_reason = _location_score(ad, profile)

        if ad.title_only:
            # Bara titel känd: låt titeln väga tyngre
            raw = 0.30 * skill_score + 0.10 * text_score + 0.45 * title_score + 0.15 * location_score
        else:
            raw = W_SKILLS * skill_score + W_TEXT * text_score + W_TITLE * title_score + W_LOCATION * location_score

        reasons: list[str] = []
        warnings: list[str] = []
        matched = sorted(all_ad_skills & profile_skills, key=lambda s: (s not in required, s))
        missing_req = sorted(required - profile_skills)
        missing_other = sorted((merit | other) - profile_skills)

        if matched:
            reasons.append(f"Du har {len(matched)} av {len(all_ad_skills)} efterfrågade kompetenser")
        if title_score >= 0.75 and profile.desired_titles:
            reasons.append("Titeln matchar dina önskade roller")
        if loc_reason:
            reasons.append(loc_reason)
        important_hits = [s for s in matched if profile.skills.get(s, 1.0) > 1.0]
        if important_hits:
            reasons.append("Dina nyckelkompetenser efterfrågas: " + ", ".join(important_hits))

        # --- Avdrag
        penalty = 0.0
        full = normalize(ad.full_text)
        hits = [x for x in exclude if x and re.search(rf"(?<![a-zåäö]){re.escape(x)}", full)]
        if hits:
            penalty += 0.35
            warnings.append("Innehåller uteslutna ord: " + ", ".join(hits))
        analysis = analyze_ad(ad)
        req_years = analysis.years
        if req_years and profile.years_experience is not None and req_years > profile.years_experience + 1:
            gap = req_years - profile.years_experience
            penalty += min(0.25, 0.06 * gap)
            warnings.append(f"Kräver {req_years} års erfarenhet (du har {profile.years_experience:g})")
        if missing_req:
            warnings.append("Saknade krav: " + ", ".join(missing_req))
        trait_hits = [t for t in analysis.traits if t in profile.traits]
        if trait_hits:
            reasons.append("Dina egenskaper efterfrågas: " + ", ".join(t.lower() for t in trait_hits))
        if "Svenska" in analysis.languages_required and "Svenska" not in profile_skills:
            warnings.append("Kräver svenska")
        if analysis.security_clearance:
            warnings.append("Kräver säkerhetsprövning")
        if ad.title_only:
            warnings.append("Endast titel känd – öppna annonsen och spara texten för exaktare matchning")

        score = int(round(max(0.0, min(1.0, raw - penalty)) * 100))
        results.append(MatchResult(
            ad=ad,
            score=score,
            skill_score=skill_score,
            text_score=text_score,
            title_score=title_score,
            location_score=location_score,
            matched_skills=matched,
            missing_required=missing_req,
            missing_other=missing_other,
            reasons=reasons,
            warnings=warnings,
            analysis=analysis,
        ))
        results[-1].tips = application_tips(analysis, results[-1], profile, profile.traits)

    results.sort(key=lambda r: r.score, reverse=True)
    return results


def dedupe(ads: list[JobAd]) -> list[JobAd]:
    """Ta bort dubbletter (samma id eller samma titel+företag). Behåll den mest kompletta."""
    out: list[JobAd] = []
    index: dict[str, int] = {}
    for ad in ads:
        keys = [ad.id, f"{normalize(ad.title)}|{normalize(ad.company)}"]
        pos = next((index[k] for k in keys if k in index), None)
        if pos is None:
            pos = len(out)
            out.append(ad)
        elif len(ad.description) > len(out[pos].description):
            out[pos] = ad
        for k in keys:
            index[k] = pos
    return out
