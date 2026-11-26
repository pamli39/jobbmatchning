"""Analys av annonser: fakta, krav och egenskaper ur svensk (och engelsk) annonstext.

Ger per annons en strukturerad sammanfattning (anställningsform, lön, sista
ansökningsdag, utbildnings-, erfarenhets- och språkkrav, eftersökta personliga
egenskaper m.m.) samt tips inför ansökan. Ger också en marknadsanalys över alla
annonser: vilka kompetenser som efterfrågas mest och vilka du oftast saknar.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from .models import JobAd, MatchResult, Profile

# ---------------------------------------------------------------- språk

_SV_WORDS = {"och", "att", "som", "för", "med", "du", "vi", "är", "har", "av", "på", "till", "en", "ett", "det", "inom", "erfarenhet"}
_EN_WORDS = {"and", "the", "to", "of", "you", "we", "are", "with", "for", "in", "is", "our", "your", "experience"}


def detect_language(text: str) -> str:
    words = re.findall(r"[a-zåäö]+", text.lower())
    sv = sum(w in _SV_WORDS for w in words) + 3 * sum(ch in "åäö" for ch in text.lower()) / 10
    en = sum(w in _EN_WORDS for w in words)
    if sv == en == 0:
        return "okänt"
    return "svenska" if sv >= en else "engelska"


# ---------------------------------------------------------------- år av erfarenhet

NUMBER_WORDS = {
    "ett": 1, "en": 1, "ett par": 2, "några": 2, "två": 2, "tre": 3, "fyra": 4, "fem": 5, "sex": 6,
    "sju": 7, "åtta": 8, "nio": 9, "tio": 10, "femton": 15,
    "one": 1, "a couple of": 2, "a few": 2, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
_NUM = r"\d{1,2}|" + "|".join(sorted((re.escape(w) for w in NUMBER_WORDS), key=len, reverse=True))
YEARS_RE = re.compile(
    rf"(?<![a-zåäö])({_NUM})\s*(?:\+|(?:-|–|till|to)\s*(?:{_NUM}))?\s*(?:års|år|years?|yrs)'?"
    rf"(?:\s+[a-zåäö\-]+){{0,4}}?\s+(?:erfarenhet|yrkeserfarenhet|arbetslivserfarenhet|experience)",
    re.IGNORECASE,
)


def required_years(text: str) -> int | None:
    years = []
    for m in YEARS_RE.finditer(text):
        raw = m.group(1).lower()
        val = int(raw) if raw.isdigit() else NUMBER_WORDS.get(raw)
        if val and 0 < val <= 25:
            years.append(val)
    return max(years) if years else None


# ---------------------------------------------------------------- fakta

def _first(patterns: list[str], text: str, flags=re.IGNORECASE) -> str:
    for p in patterns:
        m = re.search(p, text, flags)
        if m:
            return re.sub(r"\s+", " ", m.group(1)).strip(" .,:;")
    return ""


EMPLOYMENT = [
    (r"tills?\s*vidare|tillsvidareanställning|permanent|vanlig anställning", "Tillsvidare"),
    (r"provanställning", "Provanställning"),
    (r"visstid|tidsbegränsad|vikariat|föräldravikariat|temporary|fixed[- ]term", "Visstid/vikariat"),
    (r"konsultuppdrag|uppdrag som konsult|\bfreelance|contract(?:or)? role", "Konsultuppdrag"),
    (r"sommarjobb|semestervikari|summer job", "Sommarjobb"),
    (r"praktik|internship|trainee|examensarbete|exjobb|thesis", "Praktik/trainee"),
]
EXTENT = [
    (r"\bheltid\b|full[- ]time|100\s?%", "Heltid"),
    (r"\bdeltid\b|part[- ]time|\b[1-9]0\s?%", "Deltid"),
]
EDUCATION = [
    (r"civilingenjör|master(?:'s)? (?:degree|of)|masterexamen|magisterexamen", "Master/civilingenjör"),
    (r"högskoleingenjör", "Högskoleingenjör"),
    (r"kandidatexamen|bachelor", "Kandidatexamen"),
    (r"högskole(?:utbildning|examen)|universitetsutbildning|akademisk (?:utbildning|examen)|university degree|eftergymnasial", "Högskola/eftergymnasial"),
    (r"\byh[- ]utbildning|yrkeshögskol", "YH-utbildning"),
    (r"gymnasieutbildning|gymnasieexamen|gymnasiekompetens", "Gymnasieutbildning"),
    (r"legitimation|legitimerad|licensed", "Legitimation"),
    (r"doktorsexamen|\bphd\b|disputerad", "Doktorsexamen"),
]
LANGUAGES = {
    "Svenska": r"svenska|swedish",
    "Engelska": r"engelska|english",
    "Tyska": r"tyska|german",
    "Norska": r"norska|norwegian",
    "Danska": r"danska|danish",
    "Finska": r"finska|finnish",
    "Franska": r"franska|french",
    "Spanska": r"spanska|spanish",
    "Arabiska": r"arabiska|arabic",
}
REQUIRED_MARK = re.compile(
    r"\b(krav|kräver|kravet|måste|ska(?:ll)? (?:ha|kunna|vara|behärska)|behöver|förutsätter|obligatorisk|"
    r"required|must|mandatory|flytande|obehindrat|fluent)\b", re.IGNORECASE)
MERIT_MARK = re.compile(
    r"\b(meriterande|merit|meriterar|plus|fördel|önskvärt|bonus|nice to have|preferred|advantage)\b", re.IGNORECASE)

# Personliga egenskaper: kanoniskt namn -> mönster (svenska/engelska)
TRAITS: dict[str, str] = {
    "Självgående": r"självgående|självständig|eget ansvar|independent|self[- ]driven|self[- ]starter|autonomous",
    "Strukturerad": r"strukturerad|organiserad|ordningsam|structured|organi[sz]ed",
    "Noggrann": r"noggrann|detaljorienterad|sinne för detaljer|precis|attention to detail|detail[- ]oriented|meticulous",
    "Kommunikativ": r"kommunikativ|god kommunikationsförmåga|kommunicera|communication skills|communicative",
    "Samarbetsförmåga": r"samarbetsförmåga|samarbeta|lagspelare|teamspelare|team player|collaborat",
    "Lösningsorienterad": r"lösningsorienterad|problemlösa|problem[- ]solv|solution[- ]oriented",
    "Analytisk": r"analytisk|analytical",
    "Driven": r"\bdriven\b|engagerad|motiverad|passionerad|motivated|passionate|ambitiös|ambitious",
    "Flexibel": r"flexibel|anpassningsbar|flexible|adaptable",
    "Ansvarstagande": r"ansvarstagande|ansvarsfull|pålitlig|responsible|reliable|ownership",
    "Social": r"\bsocial\b|utåtriktad|relationsskapande|lätt att skapa relationer|outgoing|people person",
    "Nyfiken": r"nyfiken|lärvillig|vill utvecklas|curious|eager to learn",
    "Initiativtagande": r"initiativ|proaktiv|proactive|take initiative",
    "Serviceinriktad": r"serviceinriktad|servicemedveten|serviceminded|kundfokus|customer[- ]focused",
    "Stresstålig": r"stresstålig|hög arbetsbelastning|högt tempo|fast[- ]paced|under press|prioritera",
    "Ledaregenskaper": r"ledaregenskaper|leda och motivera|coachande|leadership skills|naturlig ledare",
    "Pedagogisk": r"pedagogisk|förklara komplexa|explain complex",
    "Prestigelös": r"prestigelös|ödmjuk|humble",
    "Kreativ": r"kreativ|innovativ|creative|innovative",
    "Affärsmässig": r"affärsmässig|affärsmannaskap|kommersiell|business[- ]minded|commercial",
}
_TRAIT_RES = {k: re.compile(v, re.IGNORECASE) for k, v in TRAITS.items()}


def extract_traits(text: str) -> list[str]:
    return [name for name, rx in _TRAIT_RES.items() if rx.search(text)]


SALARY_PATTERNS = [
    r"(?:lön|salary|lönetyp|ersättning)\s*:\s*([^\n]{3,80})",
    r"((?:fast|individuell|marknadsmässig|konkurrenskraftig) (?:månads)?lön[^.\n]{0,60})",
    r"(lön enligt (?:överenskommelse|avtal|kollektivavtal)[^.\n]{0,40})",
    r"(\d[\d\s]{2,7}\s*(?:–|-|till)\s*\d[\d\s]{2,7}\s*(?:kr|sek)[^.\n]{0,20})",
    r"((?:fast lön )?(?:plus|\+|samt) provision)",
    r"(competitive salary[^.\n]{0,40})",
]
DEADLINE_PATTERNS = [
    r"sista ansökningsdag(?:en)?\s*(?:är|:)?\s*([0-9]{1,4}[^\n.]{0,20})",
    r"ansök senast\s*(?:den)?\s*([^\n.]{3,30})",
    r"(?:application deadline|apply by|last day to apply)\s*:?\s*([^\n.]{3,30})",
]
START_PATTERNS = [
    r"(?:tillträde|startdatum|start)\s*(?::|är|sker)?\s*((?:omgående|snarast|enligt överenskommelse|[0-9]{4}-[0-9]{2}-[0-9]{2}|"
    r"(?:i |under )?(?:januari|februari|mars|april|maj|juni|juli|augusti|september|oktober|november|december)[^\n.]{0,15}))",
]
ROLLING_RE = re.compile(r"löpande urval|selection (?:is )?(?:made )?continuously|rolling basis", re.IGNORECASE)
CLEARANCE_RE = re.compile(r"säkerhetsprövning|säkerhetsklass|registerkontroll|security clearance", re.IGNORECASE)
LANG_CONTEXT_RE = re.compile(
    r"tal|skrift|språk|flytande|obehindrat|behärsk|kunskap|fluent|written|spoken|language|proficien", re.IGNORECASE)
LICENSE_RE = re.compile(r"körkort|driver'?s licen[cs]e|driving licen[cs]e", re.IGNORECASE)


@dataclass
class AdAnalysis:
    language: str = ""
    employment: list[str] = field(default_factory=list)
    extent: str = ""
    salary: str = ""
    deadline: str = ""
    start: str = ""
    education: list[str] = field(default_factory=list)
    years: int | None = None
    languages_required: list[str] = field(default_factory=list)
    languages_merit: list[str] = field(default_factory=list)
    drivers_license: str = ""  # "krav" / "meriterande" / ""
    security_clearance: bool = False
    traits: list[str] = field(default_factory=list)
    tasks: list[str] = field(default_factory=list)
    tips: list[str] = field(default_factory=list)

    def facts(self) -> list[tuple[str, str]]:
        rows = [
            ("Språk i annonsen", self.language),
            ("Anställning", ", ".join(self.employment)),
            ("Omfattning", self.extent),
            ("Lön", self.salary),
            ("Tillträde", self.start),
            ("Sista ansökningsdag", self.deadline),
            ("Utbildning", ", ".join(self.education)),
            ("Erfarenhet", f"minst {self.years} år" if self.years else ""),
            ("Språkkrav", ", ".join(self.languages_required)),
            ("Meriterande språk", ", ".join(self.languages_merit)),
            ("Körkort", self.drivers_license),
            ("Säkerhetsprövning", "Ja" if self.security_clearance else ""),
            ("Eftersökta egenskaper", ", ".join(self.traits)),
        ]
        return [(k, v) for k, v in rows if v]


def _sentences(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        out.extend(s for s in re.split(r"(?<=[.!?])\s+", line) if s.strip())
    return out


TASK_HEAD_RE = re.compile(
    r"^(dina |dina huvudsakliga )?(arbetsuppgifter|ansvarsområden|i rollen kommer du|du kommer att|"
    r"responsibilities|what you.ll do|your role|om rollen|om tjänsten)", re.IGNORECASE)


def _tasks(description: str) -> list[str]:
    lines = [ln.strip() for ln in description.splitlines() if ln.strip()]
    tasks, active = [], False
    for ln in lines:
        if TASK_HEAD_RE.match(ln) and len(ln) < 70:
            active = True
            continue
        if active:
            is_bullet = ln.startswith(("-", "•", "*"))
            if not is_bullet and len(ln) < 45 and not ln.endswith((".", ",")):
                break  # nästa rubrik
            tasks.append(ln.lstrip("-•* ").strip())
        if len(tasks) >= 6:
            break
    return tasks


def analyze_ad(ad: JobAd) -> AdAnalysis:
    text = ad.full_text
    desc = ad.description
    a = AdAnalysis(language=detect_language(desc or ad.title))

    a.employment = [label for rx, label in EMPLOYMENT if re.search(rx, text, re.IGNORECASE)]
    a.extent = next((label for rx, label in EXTENT if re.search(rx, text, re.IGNORECASE)), "")
    a.salary = _first(SALARY_PATTERNS, text)
    a.deadline = _first(DEADLINE_PATTERNS, text)
    if not a.deadline and ROLLING_RE.search(text):
        a.deadline = "Löpande urval – sök snart!"
    a.start = _first(START_PATTERNS, text)
    a.education = [label for rx, label in EDUCATION if re.search(rx, text, re.IGNORECASE)]
    a.years = required_years(desc)
    a.security_clearance = bool(CLEARANCE_RE.search(text))

    for sent in _sentences(desc):
        low = sent.lower()
        is_merit = bool(MERIT_MARK.search(sent))
        is_req = bool(REQUIRED_MARK.search(sent))
        for lang, rx in LANGUAGES.items():
            if re.search(rf"(?<![a-zåäö])(?:{rx})(?![a-zåäö])", low) and LANG_CONTEXT_RE.search(low):
                target = a.languages_merit if is_merit and not is_req else a.languages_required
                if lang not in a.languages_required + a.languages_merit:
                    target.append(lang)
        if LICENSE_RE.search(low):
            a.drivers_license = "Meriterande" if is_merit and not is_req else "Krav"

    a.traits = extract_traits(desc)
    a.tasks = _tasks(desc)
    return a


def application_tips(analysis: AdAnalysis, result: MatchResult | None, profile: Profile | None,
                     profile_traits: list[str] | None = None) -> list[str]:
    tips: list[str] = []
    if result is not None:
        top = [s for s in result.matched_skills if s not in LANGUAGES][:5]
        if top:
            tips.append("Lyft fram i CV/personligt brev: " + ", ".join(top))
        if result.missing_required:
            tips.append("Förklara hur du kompenserar för saknade krav: " + ", ".join(result.missing_required))
    if analysis.traits:
        mine = [t for t in analysis.traits if profile_traits and t in profile_traits]
        if mine:
            tips.append("Ge konkreta exempel på att du är " + ", ".join(t.lower() for t in mine))
        else:
            tips.append("Annonsen betonar: " + ", ".join(t.lower() for t in analysis.traits[:4]) + " – visa det med exempel")
    if analysis.language == "engelska":
        tips.append("Annonsen är på engelska – skriv ansökan på engelska")
    if analysis.deadline:
        tips.append(f"Sista ansökningsdag: {analysis.deadline}")
    if profile is not None and analysis.drivers_license == "Krav" and "B-körkort" not in profile.skills:
        tips.append("Körkort krävs – kontrollera att du uppfyller det")
    if analysis.security_clearance:
        tips.append("Tjänsten kräver säkerhetsprövning")
    return tips


# ---------------------------------------------------------------- marknadsanalys

@dataclass
class MarketSummary:
    n_ads: int
    top_skills: list[tuple[str, int]]
    top_gaps: list[tuple[str, int]]
    top_traits: list[tuple[str, int]]
    languages: Counter
    employment: Counter
    median_years: float | None


def market_summary(results: list[MatchResult], analyses: dict[str, AdAnalysis], profile: Profile) -> MarketSummary:
    skill_count: Counter[str] = Counter()
    gap_count: Counter[str] = Counter()
    trait_count: Counter[str] = Counter()
    langs: Counter[str] = Counter()
    emp: Counter[str] = Counter()
    years = []
    for r in results:
        if r.ad.title_only:
            continue
        skills = set(r.matched_skills) | set(r.missing_required) | set(r.missing_other)
        skill_count.update(skills)
        # Saknade krav räknas dubbelt – de stoppar oftare en ansökan
        gap_count.update({s: 2 for s in r.missing_required})
        gap_count.update(set(r.missing_other))
        an = analyses.get(r.ad.id)
        if an:
            trait_count.update(an.traits)
            langs[an.language] += 1
            emp.update(an.employment or ["Ej angivet"])
            if an.years:
                years.append(an.years)
    for s in profile.skills:
        gap_count.pop(s, None)
    years.sort()
    median = years[len(years) // 2] if years else None
    return MarketSummary(
        n_ads=sum(1 for r in results if not r.ad.title_only),
        top_skills=skill_count.most_common(12),
        top_gaps=gap_count.most_common(8),
        top_traits=trait_count.most_common(8),
        languages=langs,
        employment=emp,
        median_years=median,
    )


def format_market(m: MarketSummary, profile: Profile) -> str:
    out = [f"MARKNADSANALYS ({m.n_ads} annonser med fulltext)", ""]
    out.append("Mest efterfrågade kompetenser:")
    for s, c in m.top_skills:
        mark = "✓" if s in profile.skills else "✗"
        out.append(f"  {mark} {s:<26} {c:>3}  {'█' * c}")
    if m.top_gaps:
        out.append("\nKompetenser du oftast saknar (krav väger dubbelt):")
        out.extend(f"  • {s:<26} {c:>3}" for s, c in m.top_gaps)
    if m.top_traits:
        out.append("\nEftersökta egenskaper:")
        out.append("  " + ", ".join(f"{t} ({c})" for t, c in m.top_traits))
    if m.languages:
        out.append("\nAnnonsspråk: " + ", ".join(f"{k} {v}" for k, v in m.languages.most_common()))
    if m.employment:
        out.append("Anställningsform: " + ", ".join(f"{k} {v}" for k, v in m.employment.most_common()))
    if m.median_years:
        out.append(f"Median erfarenhetskrav: {m.median_years} år")
    return "\n".join(out)


def normalize_trait_list(values: list[str]) -> list[str]:
    """Mappa fritt angivna egenskaper från profilen till kanoniska namn."""
    out = []
    for v in values:
        hits = extract_traits(v)
        out.extend(hits or [v.strip().capitalize()])
    return list(dict.fromkeys(out))
