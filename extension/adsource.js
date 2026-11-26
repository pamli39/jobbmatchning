// Gör om det som lästs från en webbsida till en annons för motorn.

import { adFromJobtech, makeAd, parseAdText } from "./engine/engine.js";

/** Från content.js på LinkedIn. */
export function adFromLinkedIn(p) {
  if (!p) return null;
  if (p.ok) {
    const text = [
      `Titel: ${p.title}`,
      p.company && `Företag: ${p.company}`,
      `URL: ${p.url}`,
      p.title,
      p.primary,
      ...(p.insights || []),
      "Om jobbet",
      p.description,
      // Faktarader (Heltid, Hybrid …) även i beskrivningen så att analysen ser dem
      ...(p.insights || []),
    ].filter(Boolean).join("\n");
    return parseAdText(text, "linkedin");
  }
  if (p.fallbackText) {
    const ad = parseAdText(p.fallbackText, "linkedin");
    if (ad && p.url) return makeAd({ ...ad, url: p.url, id: "" });
    return ad;
  }
  return null;
}

export const PLATSBANKEN_RE = /arbetsformedlingen\.se\/platsbanken\/annonser\/(\d+)/;

/** Hämtar en Platsbanken-annons via Arbetsförmedlingens öppna API. */
export async function fetchPlatsbanken(id) {
  const resp = await fetch(`https://jobsearch.api.jobtechdev.se/ad/${id}`, { headers: { accept: "application/json" } });
  if (!resp.ok) throw new Error(`Arbetsförmedlingen svarade ${resp.status}`);
  return adFromJobtech(await resp.json());
}

/** Körs i valfri webbsida (via chrome.scripting) – markerad text, annars sidans huvudinnehåll. */
export function pageTextInjected() {
  const sel = String(window.getSelection ? window.getSelection() : "").trim();
  if (sel.length > 200) return { text: sel, url: location.href, title: document.title };
  const main = document.querySelector("main, article, [role=main]") || document.body;
  return { text: main.innerText.slice(0, 20000), url: location.href, title: document.title };
}

export function adFromPageText(r) {
  if (!r || !r.text) return null;
  const ad = parseAdText(r.text, "webbsida");
  if (ad && !ad.url && r.url) return makeAd({ ...ad, url: r.url, id: "" });
  return ad;
}
