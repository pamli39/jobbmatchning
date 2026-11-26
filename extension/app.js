// Jobbmatchning – gränssnitt för sidopanelen (Chrome/Edge), popup (Safari) och webbversionen (mobil).

import { adFromLinkedIn, adFromPageText, fetchPlatsbanken, pageTextInjected, PLATSBANKEN_RE } from "./adsource.js";
import { analysisFacts, buildProfile, makeAd, marketSummary, matchAds, parseAdText } from "./engine/engine.js";
import { initStore, loadSaved, loadSettings, onChange, saveFile, saveSaved, saveSettings } from "./store.js";

const isExt = typeof chrome !== "undefined" && !!(chrome.tabs && chrome.runtime && chrome.runtime.id);
const params = new URLSearchParams(location.search);
document.body.classList.toggle("ext", isExt);
document.body.classList.toggle("popup", params.has("popup"));

const STATUSES = { sparad: "Sparad", sokt: "Sökt", intervju: "Intervju", nej: "Ej aktuell" };
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const state = {
  settings: null,
  profile: null,
  saved: {},       // id -> { ad, status, savedAt }
  current: null,   // annonsen som visas under "Annons"
  expanded: null,  // id som är utfälld under "Sparade"
};

// ------------------------------------------------------------------ poängsättning

function hasProfile() {
  return !!(state.settings && (state.settings.cvText || "").trim());
}

/** Poängsätt annonser tillsammans med de sparade (samma underlag som i rapporten). */
function score(ads) {
  if (!hasProfile()) return new Map();
  const all = new Map(Object.values(state.saved).map((s) => [s.ad.id, s.ad]));
  for (const ad of ads) all.set(ad.id, ad);
  const results = matchAds(state.profile, [...all.values()]);
  return new Map(results.map((r) => [r.ad.id, r]));
}

// ------------------------------------------------------------------ rendering

const scoreClass = (s) => (s >= 65 ? "hi" : s >= 45 ? "mid" : "");
const chips = (arr, cls = "") => arr.map((x) => `<span class="chip ${cls}">${esc(x)}</span>`).join("");
const list = (arr, cls = "") => (arr.length ? `<ul class="list ${cls}">${arr.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "");
const sec = (title, html) => (html ? `<div class="sec"><h3>${title}</h3>${html}</div>` : "");

function resultHtml(ad, r, { compact = false } = {}) {
  const meta = [ad.company, ad.location, ad.workplace_type, ad.published].filter(Boolean).map(esc).join(" · ");
  const savedEntry = state.saved[ad.id];
  const head = `<div class="result-head">
      <div class="score ${r ? scoreClass(r.score) : ""}" title="Matchningspoäng">${r ? r.score : "–"}</div>
      <div><p class="title">${esc(ad.title)}</p><div class="meta">${meta}</div></div>
    </div>`;
  if (!r) {
    return `${compact ? "" : head}<p class="muted small">Fyll i profilen för att få poäng och analys.</p>${actionsHtml(ad, savedEntry, compact)}`;
  }
  const facts = analysisFacts(r.analysis);
  const body = `
    ${sec("Du matchar", r.matched_skills.length ? `<div class="chips">${chips(r.matched_skills, "ok")}</div>` : "")}
    ${sec("Saknade krav", r.missing_required.length ? `<div class="chips">${chips(r.missing_required, "miss")}</div>` : "")}
    ${sec("Meriterande/övrigt du saknar", r.missing_other.length ? `<div class="chips">${chips(r.missing_other.slice(0, 12))}</div>` : "")}
    ${sec("Därför", list(r.reasons))}
    ${list(r.warnings, "warn")}
    ${sec("Annonsanalys", facts.length ? `<dl class="facts">${facts.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>` : "")}
    ${sec("Arbetsuppgifter", list(r.analysis.tasks))}
    ${sec("Tips inför ansökan", list(r.tips))}
    <div class="bars">Kompetens ${Math.round(r.skill_score * 100)} · Text ${Math.round(r.text_score * 100)} · Titel ${Math.round(r.title_score * 100)} · Ort ${Math.round(r.location_score * 100)}</div>
    ${actionsHtml(ad, savedEntry, compact)}`;
  return compact ? body : head + body;
}

function actionsHtml(ad, entry, compact) {
  const open = ad.url ? `<a href="${esc(ad.url)}" target="_blank" rel="noopener"><button type="button" class="${entry ? "" : "ghost"}">Öppna &amp; sök</button></a>` : "";
  if (entry) {
    const opts = Object.entries(STATUSES).map(([k, v]) => `<option value="${k}" ${entry.status === k ? "selected" : ""}>${v}</option>`).join("");
    return `<div class="actions">${open}<select data-status="${esc(ad.id)}" aria-label="Status">${opts}</select>
      ${compact ? "" : `<span class="status-pill">Sparad</span>`}</div>`;
  }
  return `<div class="actions"><button type="button" data-save="current">Spara jobbet</button>${open}</div>`;
}

function renderCurrent() {
  $("#needProfile").hidden = hasProfile();
  const box = $("#current");
  const ad = state.current;
  if (!ad) {
    box.innerHTML = `<div class="empty card"><strong>Ingen annons än</strong>${isExt
      ? "Öppna ett jobb på LinkedIn eller Platsbanken så visas analysen här. På andra sajter: markera annonstexten och tryck “Läs sidan”, eller klistra in."
      : "Klistra in en annonstext ovan – till exempel kopierad från LinkedIn-appen eller Platsbanken."}</div>`;
    return;
  }
  const r = score([ad]).get(ad.id);
  box.innerHTML = `<div class="card">${resultHtml(ad, r)}</div>`;
}

function savedEntries() {
  const filter = $("#statusFilter").value;
  return Object.values(state.saved).filter((e) => (filter ? e.status === filter : e.status !== "nej"));
}

function renderSaved() {
  const n = Object.keys(state.saved).length;
  $("#savedCount").textContent = n ? String(n) : "";
  const entries = savedEntries();
  const scores = score([]);
  entries.sort((a, b) => (scores.get(b.ad.id)?.score ?? -1) - (scores.get(a.ad.id)?.score ?? -1));
  if (!entries.length) {
    $("#savedList").innerHTML = `<div class="empty card"><strong>Inga sparade jobb</strong>Tryck “Spara jobbet” på en annons så hamnar den här, sorterad efter poäng.</div>`;
    return;
  }
  $("#savedList").innerHTML = entries.map(({ ad, status }) => {
    const r = scores.get(ad.id);
    const opts = Object.entries(STATUSES).map(([k, v]) => `<option value="${k}" ${status === k ? "selected" : ""}>${v}</option>`).join("");
    const open = state.expanded === ad.id;
    return `<div class="card item ${status === "sokt" || status === "nej" ? "done" : ""}">
      <div class="score ${r ? scoreClass(r.score) : ""}">${r ? r.score : "–"}</div>
      <div><div class="t" data-expand="${esc(ad.id)}">${esc(ad.title)}</div>
        <div class="meta">${[ad.company, ad.location].filter(Boolean).map(esc).join(" · ")}</div></div>
      <div class="item-actions">
        <select data-status="${esc(ad.id)}" aria-label="Status">${opts}</select>
        <button class="x" data-remove="${esc(ad.id)}" title="Ta bort">×</button>
      </div>
      ${open ? `<div class="expand">${resultHtml(ad, r, { compact: true })}</div>` : ""}
    </div>`;
  }).join("");
}

function bars(rows, cls) {
  const max = Math.max(1, ...rows.map((r) => r[1]));
  return rows.map(([name, count]) => `<div class="brow ${cls(name)}"><span title="${esc(name)}">${esc(name)}</span>
    <div class="b"><i style="width:${Math.round((100 * count) / max)}%"></i></div><span>${count}</span></div>`).join("");
}

function renderMarket() {
  const box = $("#market");
  if (!hasProfile()) { box.innerHTML = `<div class="empty card"><strong>Fyll i profilen först</strong></div>`; return; }
  const results = [...score([]).values()];
  const m = marketSummary(results, state.profile);
  if (!m.n_ads) {
    box.innerHTML = `<div class="empty card"><strong>Inga sparade annonser</strong>Spara några jobb så visas vilka kompetenser som efterfrågas och var du har luckor.</div>`;
    return;
  }
  const have = (s) => (s in state.profile.skills ? "have" : "");
  const kv = (rows) => rows.map(([k, v]) => `${esc(k)} ${v}`).join(" · ");
  box.innerHTML = `
    <div class="card"><h2>Mest efterfrågade kompetenser (${m.n_ads} annonser)</h2>${bars(m.top_skills, have)}
      <p class="muted small">Grönt = finns i din profil</p></div>
    <div class="card"><h2>Dina vanligaste luckor</h2>${m.top_gaps.length ? bars(m.top_gaps, () => "gap") : "<p>Inga luckor hittades.</p>"}
      <p class="muted small">Krav väger dubbelt mot meriterande. Överväg kurs eller att lyfta närliggande erfarenhet.</p></div>
    ${m.top_traits.length ? `<div class="card"><h2>Eftersökta egenskaper</h2><div class="chips">${m.top_traits.map(([t, c]) =>
      `<span class="chip ${state.profile.traits.includes(t) ? "ok" : ""}">${esc(t)} ${c}</span>`).join("")}</div></div>` : ""}
    <div class="card small muted">Språk: ${kv(m.languages)}<br>Anställning: ${kv(m.employment)}${m.median_years ? `<br>Median erfarenhetskrav: ${m.median_years} år` : ""}</div>`;
}

function renderProfileResult() {
  if (!state.profile || !hasProfile()) return;
  const skills = Object.entries(state.profile.skills).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "sv"));
  $("#skillChips").innerHTML = skills.length
    ? skills.map(([s, w]) => `<span class="chip ok ${w > 1 ? "star" : ""}">${esc(s)}</span>`).join("")
    : `<span class="muted small">Inga kompetenser hittades – lägg till dem under “Fler kompetenser”.</span>`;
  $("#traitChips").innerHTML = state.profile.traits.length
    ? `<span class="muted small">Egenskaper:</span> ${chips(state.profile.traits)}` : "";
}

function renderAll() {
  renderCurrent();
  renderSaved();
  if (!$("#tab-marknad").hidden) renderMarket();
}

// ------------------------------------------------------------------ läsa annonser från fliken

function setSource(text) {
  $("#sourceLine").textContent = text;
}

async function activeTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return tab;
}

async function readTab({ generic = false } = {}) {
  if (!isExt) return;
  const tab = await activeTab();
  if (!tab) return;
  const url = tab.url || "";
  try {
    if (/^https:\/\/www\.linkedin\.com\/jobs/.test(url)) {
      setSource("LinkedIn – läser annonsen …");
      let payload;
      try {
        payload = await chrome.tabs.sendMessage(tab.id, { type: "jobbmatchning:getAd" });
      } catch {
        setSource("Ladda om LinkedIn-sidan (F5) så kan tillägget läsa annonsen.");
        return;
      }
      const ad = adFromLinkedIn(payload);
      if (ad && ad.description) {
        state.current = ad;
        setSource(payload.ok ? "LinkedIn" : "LinkedIn (förenklad inläsning)");
      } else {
        setSource("Välj ett jobb i listan på LinkedIn.");
      }
    } else if (PLATSBANKEN_RE.test(url)) {
      setSource("Platsbanken – hämtar annonsen …");
      state.current = await fetchPlatsbanken(url.match(PLATSBANKEN_RE)[1]);
      setSource("Platsbanken (Arbetsförmedlingen)");
    } else if (generic) {
      const [res] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: pageTextInjected });
      const ad = adFromPageText(res && res.result);
      if (ad) {
        state.current = ad;
        setSource(`Webbsida: ${new URL(res.result.url).hostname}`);
      } else setSource("Hittade ingen annonstext på sidan.");
    } else {
      setSource("Öppna en jobbannons på LinkedIn eller Platsbanken – eller tryck “Läs sidan”.");
    }
  } catch (err) {
    setSource(generic
      ? "Kunde inte läsa sidan. Klicka på tilläggets ikon först, eller klistra in texten."
      : `Kunde inte läsa annonsen: ${err.message}`);
  }
  renderCurrent();
}

// ------------------------------------------------------------------ profil

const FIELDS = ["name", "titles", "locations", "years", "traits", "important", "extra", "ignore", "exclude"];

function fillForm(s) {
  const f = $("#profileForm");
  for (const k of FIELDS) f.elements[k].value = s[k] ?? "";
  f.elements.remoteOk.checked = s.remoteOk !== false;
  $("#cvText").value = s.cvText || "";
  $("#cvStatus").textContent = s.cvText ? `CV inläst${s.cvFileName ? ` från ${s.cvFileName}` : ""} (${s.cvText.length} tecken).` : "Inget CV inläst än.";
}

function readForm() {
  const f = $("#profileForm");
  const s = { ...(state.settings || {}) };
  for (const k of FIELDS) s[k] = f.elements[k].value.trim();
  s.remoteOk = f.elements.remoteOk.checked;
  s.cvText = $("#cvText").value;
  return s;
}

async function applySettings(s, persist = true) {
  state.settings = s;
  state.profile = buildProfile(s);
  if (persist) await saveSettings(s);
  renderProfileResult();
  renderAll();
}

async function pdfToText(file) {
  const pdfjs = await import("./lib/pdfjs/pdf.min.mjs");
  pdfjs.GlobalWorkerOptions.workerSrc = new URL("./lib/pdfjs/pdf.worker.min.mjs", import.meta.url).href;
  const doc = await pdfjs.getDocument({ data: await file.arrayBuffer(), isEvalSupported: false }).promise;
  let text = "";
  for (let i = 1; i <= doc.numPages; i++) {
    const page = await doc.getPage(i);
    const content = await page.getTextContent();
    for (const item of content.items) text += item.str + (item.hasEOL ? "\n" : "");
    text += "\n";
  }
  return text;
}

// ------------------------------------------------------------------ export

async function download(name, text, statusEl) {
  const ok = await saveFile(name, text);
  if (!ok && statusEl) statusEl.textContent = "Filen kunde inte sparas här. Öppna sidan i en webbläsare på datorn och försök igen.";
}

function csv() {
  const scores = score([]);
  const rows = [["poang", "status", "titel", "foretag", "ort", "matchade", "saknade_krav", "sista_ansokningsdag", "url"]];
  for (const { ad, status } of Object.values(state.saved)) {
    const r = scores.get(ad.id);
    rows.push([r ? r.score : "", STATUSES[status] || status, ad.title, ad.company, ad.location,
      r ? r.matched_skills.join(", ") : "", r ? r.missing_required.join(", ") : "", r ? r.analysis.deadline : "", ad.url]);
  }
  return "﻿" + rows.map((row) => row.map((v) => `"${String(v ?? "").replace(/"/g, '""')}"`).join(";")).join("\r\n");
}

// ------------------------------------------------------------------ händelser

function showTab(name) {
  document.querySelectorAll("[role=tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === name)));
  document.querySelectorAll(".tab").forEach((s) => (s.hidden = s.id !== `tab-${name}`));
  if (name === "marknad") renderMarket();
  if (name === "sparade") renderSaved();
}

document.addEventListener("click", async (e) => {
  const t = e.target.closest("button, [data-goto], [data-expand], [role=tab]");
  if (!t) return;
  if (t.dataset.tab) return showTab(t.dataset.tab);
  if (t.dataset.goto) { e.preventDefault(); return showTab(t.dataset.goto); }
  if (t.dataset.expand) { state.expanded = state.expanded === t.dataset.expand ? null : t.dataset.expand; return renderSaved(); }
  if (t.dataset.save === "current" && state.current) {
    state.saved[state.current.id] = { ad: state.current, status: "sparad", savedAt: new Date().toISOString() };
    await saveSaved(state.saved);
    return renderAll();
  }
  if (t.dataset.remove) {
    delete state.saved[t.dataset.remove];
    await saveSaved(state.saved);
    return renderAll();
  }
  switch (t.id) {
    case "refreshBtn": return readTab({ generic: true });
    case "pasteToggle": $("#pasteBox").hidden = !$("#pasteBox").hidden; if (!$("#pasteBox").hidden) $("#pasteText").focus(); return;
    case "pasteGo": {
      const ad = parseAdText($("#pasteText").value, "inklistrad");
      if (!ad) return setSource("Klistra in annonstexten först.");
      const url = $("#pasteUrl").value.trim();
      state.current = url ? makeAd({ ...ad, url, id: "" }) : ad;
      setSource("Inklistrad annons");
      $("#pasteBox").hidden = true;
      return renderCurrent();
    }
    case "pasteClear": $("#pasteText").value = ""; $("#pasteUrl").value = ""; return;
    case "exportCsv": return download("jobbmatchning.csv", csv(), $("#savedNote"));
    case "backupExport":
      return download("jobbmatchning-backup.json", JSON.stringify({ version: 1, settings: state.settings, saved: state.saved }, null, 1), $("#saveStatus"));
  }
});

document.addEventListener("change", async (e) => {
  const t = e.target;
  if (t.dataset.status && state.saved[t.dataset.status]) {
    state.saved[t.dataset.status].status = t.value;
    await saveSaved(state.saved);
    return renderAll();
  }
  if (t.id === "statusFilter") return renderSaved();
  if (t.id === "cvFile" && t.files[0]) {
    const file = t.files[0];
    $("#cvStatus").textContent = "Läser CV …";
    try {
      const text = /\.pdf$/i.test(file.name) || file.type === "application/pdf" ? await pdfToText(file) : await file.text();
      $("#cvText").value = text;
      await applySettings({ ...readForm(), cvText: text, cvFileName: file.name });
      $("#cvStatus").textContent = `CV inläst från ${file.name} (${text.length} tecken) och sparat.`;
    } catch (err) {
      $("#cvStatus").textContent = `Kunde inte läsa filen: ${err.message}. Klistra in texten i stället.`;
    }
    t.value = "";
  }
  if (t.id === "backupImport" && t.files[0]) {
    try {
      const data = JSON.parse(await t.files[0].text());
      state.saved = { ...state.saved, ...(data.saved || {}) };
      await saveSaved(state.saved);
      if (data.settings) { fillForm(data.settings); await applySettings(data.settings); }
      $("#saveStatus").textContent = "Säkerhetskopian är importerad.";
      renderAll();
    } catch (err) {
      $("#saveStatus").textContent = `Kunde inte importera: ${err.message}`;
    }
    t.value = "";
  }
});

$("#profileForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  await applySettings(readForm());
  $("#saveStatus").textContent = `Sparad ${new Date().toLocaleTimeString("sv-SE", { hour: "2-digit", minute: "2-digit" })}`;
});

for (const [k, v] of Object.entries(STATUSES)) $("#statusFilter").insertAdjacentHTML("beforeend", `<option value="${k}">${v}</option>`);

// ------------------------------------------------------------------ start

(async function init() {
  const { note } = await initStore();
  if (note) { $("#storeNote").textContent = note; $("#storeNote").hidden = false; }
  state.saved = await loadSaved();
  const settings = await loadSettings();
  if (settings) {
    fillForm(settings);
    await applySettings(settings, false);
  } else {
    fillForm({});
    showTab("profil");
  }
  if (!isExt) {
    $("#pasteBox").hidden = false;
    setSource("Klistra in en annons för att analysera den.");
  }
  renderAll();

  if (isExt) {
    await readTab();
    chrome.tabs.onActivated.addListener(() => readTab());
    chrome.tabs.onUpdated.addListener(async (tabId, info) => {
      if (info.status === "complete" || info.url) {
        const tab = await activeTab();
        if (tab && tab.id === tabId) readTab();
      }
    });
    chrome.runtime.onMessage.addListener(async (msg, sender) => {
      if (msg && msg.type === "jobbmatchning:adChanged" && sender.tab) {
        const tab = await activeTab();
        if (tab && tab.id === sender.tab.id) {
          const ad = adFromLinkedIn(msg.ad);
          if (ad && ad.description) { state.current = ad; setSource("LinkedIn"); renderCurrent(); }
        }
      }
    });
    onChange(async (keys) => {
      if (keys.includes("saved")) { state.saved = await loadSaved(); renderAll(); }
    });
  }
})();
