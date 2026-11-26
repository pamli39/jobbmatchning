"""Arbetsförmedlingens öppna JobSearch-API (JobTech Dev).

Kräver ingen API-nyckel. Dokumentation: https://jobsearch.api.jobtechdev.se
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

from ..models import JobAd

API_URL = "https://jobsearch.api.jobtechdev.se/search"


def ad_from_hit(hit: dict) -> JobAd:
    addr = hit.get("workplace_address") or {}
    location = addr.get("municipality") or addr.get("region") or ""
    remote = ""
    desc = (hit.get("description") or {}).get("text") or ""
    if "distans" in desc.lower() or "remote" in desc.lower():
        remote = "Distans/Hybrid"
    return JobAd(
        title=hit.get("headline") or "",
        company=(hit.get("employer") or {}).get("name") or "",
        location=location,
        description=desc,
        url=hit.get("webpage_url") or (hit.get("application_details") or {}).get("url") or "",
        source="arbetsformedlingen",
        published=(hit.get("publication_date") or "")[:10],
        workplace_type=remote,
        id=f"af-{hit.get('id')}",
    )


def search(query: str, limit: int = 50, location: str | None = None, timeout: float = 20.0) -> list[JobAd]:
    """Sök annonser. ``location`` läggs till i fritextfrågan (t.ex. "Stockholm")."""
    q = f"{query} {location}".strip() if location else query
    ads: list[JobAd] = []
    offset = 0
    while len(ads) < limit:
        batch = min(100, limit - len(ads))
        params = urllib.parse.urlencode({"q": q, "limit": batch, "offset": offset})
        req = urllib.request.Request(f"{API_URL}?{params}", headers={"accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
        hits = data.get("hits") or []
        ads.extend(ad_from_hit(h) for h in hits)
        if len(hits) < batch:
            break
        offset += batch
    return ads
