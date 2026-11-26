"""Textverktyg: normalisering, tokenisering och TF-IDF-likhet."""

from __future__ import annotations

import html
import math
import re
from collections import Counter

STOPWORDS = set(
    """
    och i att det som en på är av för med till den har de inte om ett han men var jag sig från
    vi så kan man när år säger hon under också efter eller nu sin där vid mot ska skulle kommer
    ut får finns vara blir bli hos dig du din ditt dina oss vår våra vårt er ni era deras dem
    detta denna dessa här samt även genom inom utan mer mycket många alla andra annat både
    vill vilket vilken vilka hur vad varför eftersom då sedan över bara kunna arbeta jobba
    the and a an of to in for on with as at by from is are be or this that we you your our will
    have has it its their they them who what which about into more can all any not if than
    job role work team company position experience years year
    eller hos dess vars bland mellan enligt någon något några själv sådan sådana varje vidare
    gärna god goda bra stor stora ny nya tjänst tjänsten rollen arbetet företaget söker sök
    ansök ansökan erfarenhet erfarenheter kunskap kunskaper ha också
    """.split()
)

# Lätt stemming för svenska (och engelska) – räcker för att "utvecklar", "utvecklingen"
# och "utveckling" ska räknas som samma ord i textlikheten.
_SUFFIXES = sorted(
    """heterna hetens heten heter het andet anden ande ende arna erna orna ingen ingar ning
    ings aste are ade ens ast ing ar er or en et na at ed es a e s""".split(),
    key=len, reverse=True,
)


def stem(token: str) -> str:
    if not token.isalpha() or len(token) < 6:
        return token
    for suf in _SUFFIXES:
        if token.endswith(suf) and len(token) - len(suf) >= 4:
            return token[: -len(suf)]
    return token

TOKEN_RE = re.compile(r"[a-zåäöéü0-9][a-zåäöéü0-9+#.\-]*", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
SCRIPT_RE = re.compile(r"<(script|style)\b.*?</\1>", re.IGNORECASE | re.DOTALL)


def html_to_text(raw: str) -> str:
    raw = SCRIPT_RE.sub(" ", raw)
    raw = re.sub(r"<\s*(br|/p|/div|/li|/h\d|/tr)\b[^>]*>", "\n", raw, flags=re.IGNORECASE)
    raw = TAG_RE.sub(" ", raw)
    raw = html.unescape(raw)
    lines = [re.sub(r"[ \t ]+", " ", ln).strip() for ln in raw.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def tokenize(text: str) -> list[str]:
    tokens = []
    for t in TOKEN_RE.findall(text.lower()):
        t = t.strip(".-")
        if len(t) < 2 or t in STOPWORDS or t.isdigit():
            continue
        tokens.append(stem(t))
    return tokens


class TfIdf:
    """Enkel TF-IDF över en liten korpus (CV + annonser)."""

    def __init__(self, documents: list[str]):
        self.docs_tokens = [tokenize(d) for d in documents]
        n = len(documents)
        df: Counter[str] = Counter()
        for toks in self.docs_tokens:
            df.update(set(toks))
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}

    def vector(self, text: str) -> dict[str, float]:
        counts = Counter(tokenize(text))
        if not counts:
            return {}
        vec = {t: (1 + math.log(c)) * self.idf.get(t, 1.0) for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values()))
        return {t: v / norm for t, v in vec.items()}

    @staticmethod
    def cosine(a: dict[str, float], b: dict[str, float]) -> float:
        if len(a) > len(b):
            a, b = b, a
        return sum(v * b.get(t, 0.0) for t, v in a.items())
