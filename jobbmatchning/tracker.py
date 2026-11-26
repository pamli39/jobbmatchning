"""Håller koll på vilka annonser du sparat, sökt eller avfärdat."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

STATUSES = {
    "ny": "Ny",
    "sparad": "Sparad",
    "sokt": "Sökt",
    "intervju": "Intervju",
    "nej": "Ej aktuell",
}


class Tracker:
    def __init__(self, path: str | Path = ".jobbmatchning/status.json"):
        self.path = Path(path)
        self.data: dict[str, dict] = {}
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))

    def status(self, ad_id: str) -> str:
        return self.data.get(ad_id, {}).get("status", "ny")

    def set(self, ad_id: str, status: str, **info) -> None:
        if status not in STATUSES:
            raise ValueError(f"Okänd status '{status}'. Välj bland: {', '.join(STATUSES)}")
        entry = self.data.setdefault(ad_id, {})
        entry.update({k: v for k, v in info.items() if v})
        entry["status"] = status
        entry["datum"] = date.today().isoformat()
        self.save()

    def remember(self, ad_id: str, **info) -> None:
        """Spara annonsinfo (titel, url …) så att `ansok`/`lista` fungerar senare."""
        entry = self.data.setdefault(ad_id, {"status": "ny"})
        entry.update({k: v for k, v in info.items() if v})

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
