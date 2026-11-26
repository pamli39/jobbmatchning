"""Genererar extension/engine/data.js från Python-motorn.

Ordlistor, kompetenslexikon och textmönster har en enda källa (Python-koden).
Kör efter ändringar i lexikon eller mönster:

    python tools/export_engine_data.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jobbmatchning import analys, matcher, models, skills, text  # noqa: E402
from jobbmatchning.sources import linkedin  # noqa: E402

OUT = ROOT / "extension" / "engine" / "data.js"


def rx(p: re.Pattern | str, flags: int = re.IGNORECASE) -> dict:
    if isinstance(p, re.Pattern):
        src, fl = p.pattern, p.flags
    else:
        src, fl = p, flags
    js_flags = ""
    if fl & re.IGNORECASE:
        js_flags += "i"
    if fl & re.MULTILINE:
        js_flags += "m"
    if fl & re.DOTALL:
        js_flags += "s"
    return {"src": src, "flags": js_flags}


def build() -> dict:
    return {
        "skills": skills.SKILLS,
        "boundaryChars": skills._BOUNDARY_CHARS,
        "stopwords": sorted(text.STOPWORDS),
        "suffixes": text._SUFFIXES,
        "tokenRe": rx(text.TOKEN_RE),
        "linkedinJobRe": rx(models.LINKEDIN_JOB_RE),
        "parse": {
            "metaKeys": linkedin.META_KEYS,
            "factKeys": sorted(linkedin.FACT_KEYS),
            "metaRe": rx(linkedin.META_RE),
            "workplaceRe": rx(linkedin.WORKPLACE_RE),
            "descriptionStartRe": rx(linkedin.DESCRIPTION_START_RE),
            "sectionRe": rx(linkedin.SECTION_RE),
            "noiseRe": rx(linkedin.NOISE_RE),
            "locationHintRe": rx(linkedin.LOCATION_HINT_RE),
        },
        "matcher": {
            "weights": [matcher.W_SKILLS, matcher.W_TEXT, matcher.W_TITLE, matcher.W_LOCATION],
            "requiredHeadRe": rx(matcher.REQUIRED_HEAD_RE),
            "meritHeadRe": rx(matcher.MERIT_HEAD_RE),
            "otherHeadRe": rx(matcher.OTHER_HEAD_RE),
            "inlineRequiredRe": rx(matcher.INLINE_REQUIRED_RE),
            "inlineMeritRe": rx(matcher.INLINE_MERIT_RE),
            "titleEmployerRe": rx(matcher.TITLE_EMPLOYER_RE),
            "titleTranslations": matcher.TITLE_TRANSLATIONS,
        },
        "analys": {
            "svWords": sorted(analys._SV_WORDS),
            "enWords": sorted(analys._EN_WORDS),
            "numberWords": analys.NUMBER_WORDS,
            "yearsRe": rx(analys.YEARS_RE),
            "employment": [[p, label] for p, label in analys.EMPLOYMENT],
            "extent": [[p, label] for p, label in analys.EXTENT],
            "education": [[p, label] for p, label in analys.EDUCATION],
            "languages": analys.LANGUAGES,
            "requiredMark": rx(analys.REQUIRED_MARK),
            "meritMark": rx(analys.MERIT_MARK),
            "traits": analys.TRAITS,
            "taskHeadRe": rx(analys.TASK_HEAD_RE),
            "salary": analys.SALARY_PATTERNS,
            "deadline": analys.DEADLINE_PATTERNS,
            "start": analys.START_PATTERNS,
            "rollingRe": rx(analys.ROLLING_RE),
            "clearanceRe": rx(analys.CLEARANCE_RE),
            "langContextRe": rx(analys.LANG_CONTEXT_RE),
            "licenseRe": rx(analys.LICENSE_RE),
        },
    }


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(build(), ensure_ascii=False, indent=1)
    OUT.write_text(
        "// GENERERAD FIL – ändra inte för hand. Källa: Python-paketet jobbmatchning.\n"
        "// Uppdatera med: python tools/export_engine_data.py\n"
        f"export const DATA = {body};\n",
        encoding="utf-8",
    )
    print(f"Skrev {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
