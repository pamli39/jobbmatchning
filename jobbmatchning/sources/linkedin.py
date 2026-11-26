"""Inläsning av LinkedIn-annonser som du själv sparat.

LinkedIn erbjuder inget öppet API för jobbannonser och tillåter inte automatisk
skrapning. Därför läser vi in annonser i de format du enkelt kan spara själv:

* ``.txt`` / ``.md`` – kopiera hela annonssidan (Ctrl+A, Ctrl+C) i LinkedIn-appen
  eller webbläsaren och klistra in i en textfil. Flera annonser i samma fil kan
  separeras med en rad som bara innehåller ``---``.
* ``.html`` – "Spara sida som…" i webbläsaren.
* ``.eml`` – LinkedIns jobbmejl ("Jobbaviseringar"/"Job alerts"), sparade från
  mejlklienten. Ger titel, företag, ort och länk (beskrivning saknas).
* ``.csv`` – kolumner: titel, foretag, ort, url, beskrivning (eng. title,
  company, location, url, description fungerar också).

Valfria metadatarader överst i en textannons tolkas uttryckligen:
``Titel:``, ``Företag:``, ``Ort:``, ``URL:``, ``Typ:`` (Distans/Hybrid/På plats).
"""

from __future__ import annotations

import csv
import email
import email.policy
import re
from html.parser import HTMLParser
from pathlib import Path

from ..models import LINKEDIN_JOB_RE, JobAd, linkedin_job_url
from ..text import html_to_text

SUPPORTED = {".txt", ".md", ".html", ".htm", ".eml", ".csv"}

META_KEYS = {
    "titel": "title", "title": "title", "tjänst": "title",
    "företag": "company", "foretag": "company", "company": "company", "arbetsgivare": "company",
    "ort": "location", "plats": "location", "location": "location",
    "url": "url", "länk": "url", "lank": "url", "link": "url",
    "typ": "workplace_type", "arbetsplats": "workplace_type",
    "kommun": "location", "arbetsort": "location", "placeringsort": "location", "stad": "location",
    "publicerad": "published", "publicerat": "published",
}
# Platsbanken-/övriga faktarader som behålls i beskrivningen (för analysen)
FACT_KEYS = {"omfattning", "varaktighet", "anställningsform", "lönetyp", "lön", "sista ansökningsdag",
             "tillträde", "antal platser", "arbetstid", "referens", "yrke"}
META_RE = re.compile(r"^\s*([A-Za-zÅÄÖåäö]+)\s*:\s*(.+?)\s*$")

WORKPLACE_RE = re.compile(r"\b(distans|på distans|remote|hybrid|på plats|on-site|onsite)\b", re.IGNORECASE)
DESCRIPTION_START_RE = re.compile(
    r"^(om jobbet|about the job|om tjänsten|om rollen|om oss|job description|beskrivning|arbetsuppgifter)\b",
    re.IGNORECASE,
)
SECTION_RE = re.compile(
    r"^(dina arbetsuppgifter|arbetsuppgifter|ansvarsområden|i rollen|vi tror att du|vi söker|vem är du|"
    r"vem söker vi|om dig|din profil|din bakgrund|profil|krav|kvalifikationer|meriterande|om oss|"
    r"om företaget|vi erbjuder|requirements|qualifications|responsibilities|what you|who you|about you)\b",
    re.IGNORECASE,
)
# LinkedIn-brus som ofta följer med när man kopierar sidan
NOISE_RE = re.compile(
    r"^(ansök|easy apply|enkel ansökan|spara|save|visa mer|show more|see more|visa mindre|"
    r"promoted|marknadsförd|\d+ (sökande|applicants|klick)|.*(dagar|veckor|timmar|days|weeks|hours) (sedan|ago).*|"
    r"heltid|deltid|full-time|part-time|tillsvidare|visstid|.*anställda.*|.*employees.*|"
    r"logga in|sign in|gå med|join now|meddelande|message)$",
    re.IGNORECASE,
)
LOCATION_HINT_RE = re.compile(
    r"(sverige|sweden|län|county|stockholm|göteborg|malmö|uppsala|linköping|örebro|västerås|"
    r"helsingborg|norrköping|jönköping|umeå|lund|borås|sundsvall|gävle|luleå|karlstad|växjö|"
    r"distans|remote)",
    re.IGNORECASE,
)


def parse_ad_text(text: str, source: str = "linkedin") -> JobAd | None:
    """Tolka en inklistrad annons (t.ex. kopierad från LinkedIn)."""
    lines = [ln.strip() for ln in text.strip().splitlines()]
    lines = [ln for ln in lines if ln]
    if not lines:
        return None

    # Metadatarader ("Titel: …", "Kommun: Umeå", "Sista ansökningsdag: …") bland de första raderna
    meta: dict[str, str] = {}
    facts: list[str] = []
    body: list[str] = []
    for i, ln in enumerate(lines):
        m = META_RE.match(ln)
        key = m.group(1).lower() if m else ""
        if m and key in META_KEYS and i < 20:
            meta.setdefault(META_KEYS[key], m.group(2))
            continue
        if i < 20 and re.match(rf"^\s*({'|'.join(FACT_KEYS)})\s*:", ln, re.IGNORECASE):
            facts.append(ln)
            continue
        body.append(ln)
    if not body:
        body = [meta.get("title", "")]

    url = meta.get("url", "")
    if not url:
        m = LINKEDIN_JOB_RE.search(text)
        if m:
            url = linkedin_job_url(m.group(1))
        else:
            m = re.search(r"https?://\S+", text)
            url = m.group(0) if m else ""

    # Header = rader före "Om jobbet"/"About the job"
    # Rubrikdelen (titel, företag, ort …) slutar vid "Om jobbet", första sektionsrubrik,
    # första punktlista eller första långa textrad – dock senast efter 6 rader.
    split, skip = min(6, len(body)), 0
    for i, ln in enumerate(body[:7]):
        if i == 0:
            continue
        if DESCRIPTION_START_RE.match(ln):
            split, skip = i, 1
            break
        if SECTION_RE.match(ln) or ln.startswith(("-", "•", "*")) or len(ln) > 90:
            split = i
            break
    header, description = body[:split], body[split + skip:]

    # Dela LinkedIn-rader som "Företag · Ort · 2 dagar sedan" i delar och släng brus
    header_clean = []
    for ln in header:
        if ln.startswith("http"):
            continue
        parts = [p.strip() for p in re.split(r"\s+[·•|]\s+", ln) if p.strip()]
        parts = [p for p in parts if not NOISE_RE.match(p)]
        if parts:
            header_clean.append(" · ".join(parts))

    workplace = meta.get("workplace_type", "")
    if not workplace:
        m = WORKPLACE_RE.search(" ".join(header))
        if m:
            workplace = m.group(1).capitalize()

    title = meta.get("title") or (header_clean[0] if header_clean else body[0])
    company = meta.get("company", "")
    location = meta.get("location", "")

    rest = [ln for ln in header_clean if ln != title]
    for ln in rest:
        # LinkedIn-format: "Företag · Stockholm, Stockholms län, Sverige · 3 dagar sedan"
        parts = [p.strip() for p in re.split(r"\s+[·•|]\s+", ln) if p.strip()]
        for part in parts:
            if not location and LOCATION_HINT_RE.search(part) and not WORKPLACE_RE.fullmatch(part):
                location = part
            elif (not company and not LOCATION_HINT_RE.search(part) and not WORKPLACE_RE.fullmatch(part)
                  and len(part) < 80):
                company = part

    desc_text = "\n".join(description) if description else "\n".join(body[1:])
    if facts:
        desc_text = "\n".join(facts) + "\n\n" + desc_text
    return JobAd(
        title=title,
        company=company,
        location=location,
        description=desc_text,
        url=url,
        source=source,
        workplace_type=workplace,
        published=meta.get("published", ""),
    )


class _JobLinkParser(HTMLParser):
    """Plockar ut jobblänkar och kringliggande text ur LinkedIns jobbmejl."""

    def __init__(self) -> None:
        super().__init__()
        self.jobs: dict[str, list[str]] = {}
        self._current: str | None = None
        self._order: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href") or ""
            m = LINKEDIN_JOB_RE.search(href)
            if m:
                self._current = m.group(1)
                if self._current not in self.jobs:
                    self.jobs[self._current] = []
                    self._order.append(self._current)

    def handle_endtag(self, tag):
        if tag == "a":
            self._current = None

    def handle_data(self, data):
        if self._current:
            txt = re.sub(r"\s+", " ", data).strip()
            if txt:
                self.jobs[self._current].append(txt)

    def results(self) -> list[tuple[str, list[str]]]:
        return [(jid, self.jobs[jid]) for jid in self._order]


def parse_alert_email(raw: bytes | str) -> list[JobAd]:
    """Tolka ett LinkedIn-jobbmejl (.eml)."""
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    html_part = msg.get_body(preferencelist=("html",))
    text_part = msg.get_body(preferencelist=("plain",))
    ads: list[JobAd] = []

    if html_part is not None:
        parser = _JobLinkParser()
        parser.feed(html_part.get_content())
        for job_id, texts in parser.results():
            texts = [t for t in texts if not NOISE_RE.match(t) and t.lower() not in {"visa jobb", "view job"}]
            if not texts:
                continue
            title = texts[0]
            company = location = ""
            for t in texts[1:]:
                parts = [p.strip() for p in re.split(r"\s+[·•|]\s+", t) if p.strip()]
                for part in parts:
                    if not location and LOCATION_HINT_RE.search(part):
                        location = part
                    elif not company:
                        company = part
            ads.append(JobAd(title=title, company=company, location=location,
                             url=linkedin_job_url(job_id), source="linkedin-mejl", title_only=True))
    elif text_part is not None:
        # Textversion: block med titel/företag/ort följt av en länk
        lines = [ln.strip() for ln in text_part.get_content().splitlines()]
        buf: list[str] = []
        seen = set()
        for ln in lines:
            m = LINKEDIN_JOB_RE.search(ln)
            if m:
                block = [b for b in buf if b and not NOISE_RE.match(b)][-3:]
                if block and m.group(1) not in seen:
                    seen.add(m.group(1))
                    ads.append(JobAd(
                        title=block[0],
                        company=block[1] if len(block) > 1 else "",
                        location=block[2] if len(block) > 2 else "",
                        url=linkedin_job_url(m.group(1)),
                        source="linkedin-mejl",
                        title_only=True,
                    ))
                buf = []
            elif ln:
                buf.append(ln)
    return ads


def parse_csv(path: Path) -> list[JobAd]:
    aliases = {
        "title": ("titel", "title", "tjänst"),
        "company": ("foretag", "företag", "company", "arbetsgivare"),
        "location": ("ort", "location", "plats"),
        "url": ("url", "länk", "link"),
        "description": ("beskrivning", "description", "text"),
    }
    ads = []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            low = {k.strip().lower(): (v or "") for k, v in row.items() if k}
            vals = {field: next((low[a] for a in names if a in low), "") for field, names in aliases.items()}
            if vals["title"]:
                ads.append(JobAd(**vals, source="csv", title_only=not vals["description"]))
    return ads


def load_path(path: str | Path) -> list[JobAd]:
    """Läs annonser från en fil eller en mapp (rekursivt)."""
    path = Path(path)
    if path.is_dir():
        ads: list[JobAd] = []
        for p in sorted(path.rglob("*")):
            if p.is_file() and p.suffix.lower() in SUPPORTED:
                ads.extend(load_path(p))
        return ads

    suffix = path.suffix.lower()
    if suffix == ".eml":
        return parse_alert_email(path.read_bytes())
    if suffix == ".csv":
        return parse_csv(path)
    raw = path.read_text(encoding="utf-8", errors="replace")
    if suffix in {".html", ".htm"}:
        raw = html_to_text(raw)
    chunks = re.split(r"^\s*-{3,}\s*$", raw, flags=re.MULTILINE)
    ads = []
    for chunk in chunks:
        ad = parse_ad_text(chunk)
        if ad:
            ads.append(ad)
    return ads
