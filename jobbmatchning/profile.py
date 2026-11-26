"""Läs in CV och profilinställningar."""

from __future__ import annotations

import tomllib
from pathlib import Path

from .analys import extract_traits, normalize_trait_list
from .models import Profile
from .skills import canonical, extract_skills
from .text import html_to_text


def read_document(path: str | Path) -> str:
    """Läs text ur .txt/.md/.html/.pdf/.docx."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:  # pragma: no cover
            raise SystemExit("PDF-stöd kräver pypdf: pip install 'jobbmatchning[pdf]'") from exc
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if suffix == ".docx":
        try:
            import docx
        except ImportError as exc:  # pragma: no cover
            raise SystemExit("Word-stöd kräver python-docx: pip install 'jobbmatchning[docx]'") from exc
        d = docx.Document(str(path))
        return "\n".join(p.text for p in d.paragraphs)
    raw = path.read_text(encoding="utf-8", errors="replace")
    if suffix in {".html", ".htm"}:
        return html_to_text(raw)
    return raw


def _as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


def load_profile(config_path: str | Path, cv_path: str | Path | None = None) -> tuple[Profile, dict[str, list[str]]]:
    """Läs profilfil (TOML) och CV. Returnerar profil + extra kompetenslexikon.

    Extra-lexikonet innehåller kompetenser du själv angett som inte finns i
    standardlexikonet, så att de också kan hittas i annonserna.
    """
    config_path = Path(config_path)
    cfg = tomllib.loads(config_path.read_text(encoding="utf-8"))
    p = cfg.get("profil", {})
    k = cfg.get("kompetenser", {})
    f = cfg.get("filter", {})

    extra_lexicon: dict[str, list[str]] = {
        name: _as_list(aliases) for name, aliases in k.get("synonymer", {}).items()
    }

    cv_file = cv_path or p.get("cv")
    cv_text = ""
    if cv_file:
        cv_file = Path(cv_file)
        if not cv_file.is_absolute():
            cv_file = config_path.parent / cv_file
        cv_text = read_document(cv_file)

    skills: dict[str, float] = {s: 1.0 for s in extract_skills(cv_text, extra_lexicon)}

    for raw in _as_list(k.get("extra")) + _as_list(k.get("viktiga")):
        name = canonical(raw, extra_lexicon)
        if name not in extract_skills(name, extra_lexicon) and name not in extra_lexicon:
            extra_lexicon[name] = [name.lower()]
        skills.setdefault(name, 1.0)
    for raw in _as_list(k.get("viktiga")):
        skills[canonical(raw, extra_lexicon)] = 2.0
    for raw in _as_list(k.get("ignorera")):
        skills.pop(canonical(raw, extra_lexicon), None)

    profile = Profile(
        name=p.get("namn", ""),
        cv_text=cv_text,
        skills=skills,
        desired_titles=_as_list(p.get("onskade_titlar")),
        locations=_as_list(p.get("orter")),
        remote_ok=bool(p.get("distans_ok", True)),
        years_experience=p.get("erfarenhet_ar"),
        traits=normalize_trait_list(_as_list(p.get("egenskaper"))) or extract_traits(cv_text),
        exclude_keywords=_as_list(f.get("uteslut")),
        min_score=int(f.get("min_poang", 0)),
    )
    return profile, extra_lexicon
