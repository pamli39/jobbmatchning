// Lagring av profil och sparade jobb.
//  • Tillägget (Chrome/Edge/Safari): chrome.storage.local – bara på din dator.
//  • Publicerad webbversion (claude.ai): privat databas under data/users/<ditt id>/ –
//    bara du kan läsa den, inte ens sidans ägare, och den följer med mellan enheter.
//  • Annars: webbläsarens localStorage (bara den här webbläsaren).

const ext = typeof chrome !== "undefined" && !!(chrome.storage && chrome.storage.local && chrome.runtime && chrome.runtime.id);
const PREFIX = "jobbmatchning:";

let mode = "local";
let db = null;
let uid = null;
let downloads = null;
const savedCache = new Map(); // id -> JSON (för att bara skriva det som ändrats)

function withTimeout(promise, ms) {
  return Promise.race([promise, new Promise((_, rej) => setTimeout(() => rej(new Error("timeout")), ms))]);
}

function localGet(key, fallback) {
  try {
    const raw = localStorage.getItem(PREFIX + key);
    return raw == null ? fallback : JSON.parse(raw);
  } catch {
    return fallback;
  }
}
function localSet(key, value) {
  try {
    localStorage.setItem(PREFIX + key, JSON.stringify(value));
  } catch {
    /* privat läge eller blockerad lagring – sidan fungerar ändå under besöket */
  }
}

/** Välj lagring. Returnerar { mode, note } där note förklarar för användaren var datan finns. */
export async function initStore() {
  if (ext) {
    mode = "ext";
    return { mode, note: "" };
  }
  const claude = typeof window !== "undefined" && window.claude && typeof window.claude.use === "function" ? window.claude : null;
  if (claude) {
    try {
      const [dbNs, user, dl] = await Promise.all([claude.use("db"), claude.use("user"), claude.use("downloads")]);
      downloads = dl;
      uid = user ? await user.id() : null;
      if (dbNs && uid) {
        db = dbNs;
        mode = "db";
        return { mode, note: "" };
      }
    } catch {
      /* faller tillbaka till localStorage */
    }
  }
  mode = "local";
  return { mode, note: "Profilen och sparade jobb sparas bara i den här webbläsaren. Logga in på claude.ai för att spara dem i ditt konto." };
}

const settingsRef = () => db.doc(`data/users/${uid}/settings`);
const jobsRef = () => db.doc(`data/users/${uid}/jobs`).collection("items");
const safeId = (id) => String(id).replace(/[^A-Za-z0-9_\-.~:@+]/g, "_");

export async function loadSettings() {
  if (mode === "ext") return (await chrome.storage.local.get("settings")).settings ?? null;
  if (mode === "db") {
    try {
      const snap = await withTimeout(settingsRef().get(), 10000);
      return snap.exists ? { ...snap.data() } : null;
    } catch {
      return localGet("settings", null);
    }
  }
  return localGet("settings", null);
}

export async function saveSettings(settings) {
  if (mode === "ext") return chrome.storage.local.set({ settings });
  if (mode === "db") return settingsRef().set(JSON.parse(JSON.stringify(settings)));
  return localSet("settings", settings);
}

export async function loadSaved() {
  let map = {};
  if (mode === "ext") map = (await chrome.storage.local.get("saved")).saved ?? {};
  else if (mode === "db") {
    try {
      const snap = await withTimeout(jobsRef().get(), 10000);
      for (const d of snap.docs) {
        const e = d.data();
        if (e && e.ad && e.ad.id) map[e.ad.id] = { ...e };
      }
    } catch {
      map = localGet("saved", {});
    }
  } else map = localGet("saved", {});
  savedCache.clear();
  for (const [id, e] of Object.entries(map)) savedCache.set(id, JSON.stringify(e));
  return map;
}

/** Spara hela listan; i databasläget skrivs bara de jobb som ändrats eller tagits bort. */
export async function saveSaved(map) {
  if (mode === "ext") return chrome.storage.local.set({ saved: map });
  if (mode === "local") return localSet("saved", map);
  for (const [id, entry] of Object.entries(map)) {
    const json = JSON.stringify(entry);
    if (savedCache.get(id) !== json) {
      await jobsRef().doc(safeId(id)).set(JSON.parse(json));
      savedCache.set(id, json);
    }
  }
  for (const id of [...savedCache.keys()]) {
    if (!(id in map)) {
      await jobsRef().doc(safeId(id)).delete();
      savedCache.delete(id);
    }
  }
}

/** Anropas när profil eller sparade jobb ändrats i en annan flik/panel (tillägget). */
export function onChange(callback) {
  if (mode === "ext") chrome.storage.onChanged.addListener((changes, area) => area === "local" && callback(Object.keys(changes)));
}

/** Erbjud en fil att spara (CSV/säkerhetskopia). Returnerar false om det inte går här. */
export async function saveFile(filename, text) {
  if (mode !== "ext" && downloads) {
    try {
      await downloads.save({ filename, data: text });
      return true;
    } catch {
      return false;
    }
  }
  if (mode !== "ext" && typeof window !== "undefined" && window.claude) return false;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: filename.endsWith(".csv") ? "text/csv;charset=utf-8" : "application/json" }));
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  return true;
}

export const storeMode = () => mode;
