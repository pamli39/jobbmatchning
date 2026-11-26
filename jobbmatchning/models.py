"""Datamodeller."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .analys import AdAnalysis

LINKEDIN_JOB_RE = re.compile(r"linkedin\.com/(?:comm/)?jobs/view/(?:[^/?\s]*?-)?(\d{6,})")


def linkedin_job_url(job_id: str) -> str:
    return f"https://www.linkedin.com/jobs/view/{job_id}/"


@dataclass
class JobAd:
    title: str
    company: str = ""
    location: str = ""
    description: str = ""
    url: str = ""
    source: str = "manuell"
    published: str = ""
    workplace_type: str = ""  # t.ex. "Distans", "Hybrid", "På plats"
    title_only: bool = False  # True när vi bara vet titel/företag (t.ex. från jobbmejl)
    id: str = ""

    def __post_init__(self) -> None:
        self.title = self.title.strip()
        self.company = self.company.strip()
        self.location = self.location.strip()
        if not self.id:
            self.id = self.make_id()

    def make_id(self) -> str:
        if self.url:
            m = LINKEDIN_JOB_RE.search(self.url)
            if m:
                return f"li-{m.group(1)}"
        key = f"{self.title.lower()}|{self.company.lower()}|{self.location.lower()}"
        return "ad-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]

    @property
    def full_text(self) -> str:
        return "\n".join(
            p for p in (self.title, self.company, self.location, self.workplace_type, self.description) if p
        )


@dataclass
class Profile:
    name: str = ""
    cv_text: str = ""
    skills: dict[str, float] = field(default_factory=dict)  # kanonisk kompetens -> vikt
    desired_titles: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=list)
    remote_ok: bool = True
    years_experience: float | None = None
    traits: list[str] = field(default_factory=list)  # personliga egenskaper, t.ex. "Noggrann"
    exclude_keywords: list[str] = field(default_factory=list)
    min_score: int = 0


@dataclass
class MatchResult:
    ad: JobAd
    score: int
    skill_score: float
    text_score: float
    title_score: float
    location_score: float
    matched_skills: list[str] = field(default_factory=list)
    missing_required: list[str] = field(default_factory=list)
    missing_other: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    status: str = "ny"
    analysis: "AdAnalysis | None" = None
    tips: list[str] = field(default_factory=list)
