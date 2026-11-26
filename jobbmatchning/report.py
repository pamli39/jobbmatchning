"""Rapporter: terminaltabell, CSV och en fristående HTML-sida."""

from __future__ import annotations

import csv
import html
import json
from datetime import datetime
from pathlib import Path

from .models import MatchResult, Profile
from .tracker import STATUSES


def terminal_table(results: list[MatchResult], limit: int = 20) -> str:
    lines = [f"{'Poäng':>5}  {'Status':<10} {'Titel':<42} {'Företag':<24} {'Ort':<18} Id"]
    lines.append("-" * 118)
    for r in results[:limit]:
        a = r.ad
        lines.append(
            f"{r.score:>5}  {STATUSES.get(r.status, r.status):<10} {a.title[:42]:<42} "
            f"{a.company[:24]:<24} {a.location[:18]:<18} {a.id}"
        )
    return "\n".join(lines)


def write_csv(results: list[MatchResult], path: str | Path) -> None:
    with Path(path).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["poang", "status", "titel", "foretag", "ort", "kalla", "matchade", "saknade_krav", "varningar", "url", "id"])
        for r in results:
            a = r.ad
            w.writerow([
                r.score, r.status, a.title, a.company, a.location, a.source,
                ", ".join(r.matched_skills), ", ".join(r.missing_required),
                " | ".join(r.warnings), a.url, a.id,
            ])


def _result_dict(r: MatchResult) -> dict:
    a = r.ad
    snippet = " ".join(a.description.split())[:400]
    return {
        "id": a.id,
        "score": r.score,
        "status": r.status,
        "title": a.title,
        "company": a.company,
        "location": a.location,
        "workplace": a.workplace_type,
        "source": a.source,
        "published": a.published,
        "url": a.url,
        "snippet": snippet,
        "matched": r.matched_skills,
        "missingReq": r.missing_required,
        "missingOther": r.missing_other[:12],
        "reasons": r.reasons,
        "warnings": r.warnings,
        "parts": {
            "Kompetenser": round(r.skill_score * 100),
            "Text": round(r.text_score * 100),
            "Titel": round(r.title_score * 100),
            "Ort": round(r.location_score * 100),
        },
    }


def write_html(results: list[MatchResult], profile: Profile, path: str | Path) -> None:
    payload = json.dumps([_result_dict(r) for r in results], ensure_ascii=False).replace("</", "<\\/")
    statuses = json.dumps(STATUSES, ensure_ascii=False)
    skills = ", ".join(sorted(profile.skills)) or "–"
    page = (
        _TEMPLATE.replace("__DATA__", payload)
        .replace("__STATUSES__", statuses)
        .replace("__NAME__", html.escape(profile.name or "min profil"))
        .replace("__SKILLS__", html.escape(skills))
        .replace("__DATE__", datetime.now().strftime("%Y-%m-%d %H:%M"))
        .replace("__COUNT__", str(len(results)))
    )
    Path(path).write_text(page, encoding="utf-8")


_TEMPLATE = r"""<!doctype html>
<html lang="sv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Jobbmatchning</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--text:#1b1f24;--muted:#5b6470;--line:#e3e6ea;--accent:#0a66c2;
--good:#127a3e;--goodbg:#e3f4ea;--bad:#b42318;--badbg:#fdeceb;--chip:#eef1f4;--warn:#8a5a00;}
@media (prefers-color-scheme:dark){:root{--bg:#111418;--card:#1a1f25;--text:#e8ebef;--muted:#9aa4b0;--line:#2b323a;
--accent:#5aa9ff;--good:#6fd39a;--goodbg:#173323;--bad:#ff8a80;--badbg:#3a1d1b;--chip:#252c34;--warn:#f0c065;}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:960px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:24px;margin:0 0 4px}
.sub{color:var(--muted);font-size:14px;margin-bottom:16px}
.skills{color:var(--muted);font-size:13px;margin-bottom:20px}
.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;background:var(--card);border:1px solid var(--line);
border-radius:10px;padding:12px;margin-bottom:16px;position:sticky;top:0;z-index:2}
.bar input[type=search],.bar select{font:inherit;padding:6px 10px;border:1px solid var(--line);border-radius:8px;
background:var(--bg);color:var(--text)}
.bar input[type=search]{flex:1;min-width:160px}
.bar label{font-size:13px;color:var(--muted);display:flex;align-items:center;gap:6px}
.count{font-size:13px;color:var(--muted);margin-left:auto}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin-bottom:12px;
display:grid;grid-template-columns:64px 1fr;gap:14px}
.card.done{opacity:.6}
.score{width:64px;height:64px;border-radius:50%;display:grid;place-items:center;font-weight:700;font-size:20px;
border:4px solid var(--line)}
.s-hi{border-color:var(--good);color:var(--good)}.s-mid{border-color:var(--accent);color:var(--accent)}
.s-lo{border-color:var(--line);color:var(--muted)}
.title{font-size:17px;font-weight:600;margin:0}
.title a{color:inherit;text-decoration:none}.title a:hover{text-decoration:underline}
.meta{color:var(--muted);font-size:13px;margin:2px 0 8px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}
.chip{font-size:12px;padding:2px 8px;border-radius:999px;background:var(--chip)}
.chip.ok{background:var(--goodbg);color:var(--good)}.chip.miss{background:var(--badbg);color:var(--bad)}
.reasons{font-size:13px;margin:6px 0 0;padding-left:18px}
.warn{color:var(--warn)}
.snip{font-size:13px;color:var(--muted);margin-top:8px}
.parts{font-size:12px;color:var(--muted);margin-top:6px}
.actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px;align-items:center}
.btn{font:inherit;font-size:14px;padding:7px 14px;border-radius:8px;border:1px solid var(--accent);background:var(--accent);
color:#fff;text-decoration:none;cursor:pointer}
.btn.ghost{background:transparent;color:var(--accent)}
.actions select{font:inherit;font-size:13px;padding:5px 8px;border-radius:8px;border:1px solid var(--line);
background:var(--bg);color:var(--text)}
code{font-size:12px;color:var(--muted)}
@media (max-width:560px){.card{grid-template-columns:1fr}.score{width:52px;height:52px;font-size:17px}}
</style>
</head>
<body>
<div class="wrap">
<h1>Jobbmatchning</h1>
<div class="sub">__COUNT__ annonser matchade mot __NAME__ · __DATE__</div>
<div class="skills"><strong>Dina kompetenser:</strong> __SKILLS__</div>
<div class="bar">
 <input type="search" id="q" placeholder="Filtrera på titel, företag, kompetens …">
 <label>Minst <input type="range" id="min" min="0" max="100" step="5" value="0"> <span id="minv">0</span></label>
 <select id="st"><option value="">Alla statusar</option></select>
 <span class="count" id="count"></span>
</div>
<div id="list"></div>
</div>
<script>
const DATA = __DATA__;
const STATUSES = __STATUSES__;
const KEY = "jobbmatchning-status";
let local = {};
try { local = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(local)); } catch (e) {} };
const statusOf = d => local[d.id] || d.status || "ny";
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const st = document.getElementById("st");
for (const [k, v] of Object.entries(STATUSES)) st.insertAdjacentHTML("beforeend", `<option value="${k}">${v}</option>`);

function card(d) {
  const s = statusOf(d);
  const cls = d.score >= 65 ? "s-hi" : d.score >= 45 ? "s-mid" : "s-lo";
  const opts = Object.entries(STATUSES).map(([k, v]) => `<option value="${k}" ${k === s ? "selected" : ""}>${v}</option>`).join("");
  const chips = (arr, c) => arr.map(x => `<span class="chip ${c}">${esc(x)}</span>`).join("");
  const meta = [d.company, d.location, d.workplace, d.source, d.published].filter(Boolean).map(esc).join(" · ");
  const link = d.url ? `<a class="btn" href="${esc(d.url)}" target="_blank" rel="noopener" data-apply="${esc(d.id)}">Öppna &amp; sök</a>` : "";
  return `<div class="card ${["sokt","nej"].includes(s) ? "done" : ""}">
   <div class="score ${cls}">${d.score}</div>
   <div>
    <p class="title">${d.url ? `<a href="${esc(d.url)}" target="_blank" rel="noopener">${esc(d.title)}</a>` : esc(d.title)}</p>
    <div class="meta">${meta}</div>
    ${d.matched.length ? `<div class="chips">${chips(d.matched, "ok")}</div>` : ""}
    ${d.missingReq.length || d.missingOther.length ? `<div class="chips">${chips(d.missingReq, "miss")}${chips(d.missingOther, "")}</div>` : ""}
    <ul class="reasons">${d.reasons.map(r => `<li>${esc(r)}</li>`).join("")}${d.warnings.map(w => `<li class="warn">${esc(w)}</li>`).join("")}</ul>
    ${d.snippet ? `<div class="snip">${esc(d.snippet)}…</div>` : ""}
    <div class="parts">${Object.entries(d.parts).map(([k, v]) => `${k} ${v}`).join(" · ")}</div>
    <div class="actions">${link}
     <select data-id="${esc(d.id)}">${opts}</select>
     <code>jobbmatch ansok ${esc(d.id)}</code>
    </div>
   </div></div>`;
}

function render() {
  const q = document.getElementById("q").value.toLowerCase();
  const min = +document.getElementById("min").value;
  const sf = st.value;
  document.getElementById("minv").textContent = min;
  const rows = DATA.filter(d => d.score >= min && (!sf || statusOf(d) === sf) &&
    (!q || [d.title, d.company, d.location, ...d.matched, ...d.missingReq].join(" ").toLowerCase().includes(q)));
  document.getElementById("list").innerHTML = rows.map(card).join("") || "<p>Inga annonser matchar filtret.</p>";
  document.getElementById("count").textContent = `${rows.length} av ${DATA.length}`;
}
document.addEventListener("input", e => { if (["q", "min", "st"].includes(e.target.id)) render(); });
document.addEventListener("change", e => {
  const id = e.target.dataset.id; if (id) { local[id] = e.target.value; save(); render(); }
});
document.addEventListener("click", e => {
  const id = e.target.dataset.apply;
  if (id && statusOf(DATA.find(d => d.id === id)) === "ny") { local[id] = "sparad"; save(); setTimeout(render, 300); }
});
render();
</script>
</body>
</html>
"""
