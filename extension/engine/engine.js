// Matchningsmotor för webbläsaren – en direkt översättning av Python-paketet jobbmatchning
// (text.py, skills.py, sources/linkedin.py, analys.py, matcher.py, profile.py).
// Mönster och ordlistor kommer från data.js som genereras från Python-koden, så att
// båda versionerna alltid använder samma lexikon. Allt körs lokalt – inget skickas iväg.

import { DATA } from "./data.js";

// ------------------------------------------------------------------ regex-hjälp

// JS \b är bara ASCII – ersätt med en ordgräns som även förstår å, ä, ö, é …
const WC = "0-9A-Za-z_\\u00C0-\\u024F";
const WB = `(?:(?<![${WC}])(?=[${WC}])|(?<=[${WC}])(?![${WC}]))`;

function toSrc(spec) {
  return (typeof spec === "string" ? spec : spec.src).replace(/\\b/g, WB);
}
function flagsOf(spec, extra = "") {
  const f = (typeof spec === "string" ? "i" : spec.flags) + extra;
  return [...new Set(f)].join("");
}
/** Motsvarar re.compile(...) – search() i Python = .test()/.exec() här. */
export function rx(spec, extra = "") {
  return new RegExp(toSrc(spec), flagsOf(spec, extra));
}
/** Motsvarar Pythons re.match (förankrad i början). */
function rxMatch(spec) {
  return new RegExp(`^(?:${toSrc(spec)})`, flagsOf(spec));
}
/** Motsvarar Pythons re.fullmatch. */
function rxFull(spec) {
  return new RegExp(`^(?:${toSrc(spec)})$`, flagsOf(spec));
}
export function escapeRe(s) {
  return s.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&");
}
const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
const sortStr = (arr) => [...arr].sort(cmp);
const splitLines = (s) => s.split(/\r\n|\r|\n/);
const startsWithAny = (s, arr) => arr.some((p) => s.startsWith(p));
function pyRound(x) {
  const f = Math.floor(x);
  const diff = x - f;
  if (Math.abs(diff - 0.5) < 1e-12) return f % 2 === 0 ? f : f + 1;
  return Math.round(x);
}
function stripChars(s, chars) {
  let a = 0, b = s.length;
  while (a < b && chars.includes(s[a])) a++;
  while (b > a && chars.includes(s[b - 1])) b--;
  return s.slice(a, b);
}
const capitalize = (s) => (s ? s[0].toUpperCase() + s.slice(1).toLowerCase() : s);

// ------------------------------------------------------------------ text.py

const STOPWORDS = new Set(DATA.stopwords);
const SUFFIXES = DATA.suffixes;
const TOKEN_RE = rx(DATA.tokenRe, "g");

export function normalize(text) {
  return text.toLowerCase().replace(/\s+/g, " ").trim();
}

export function stem(token) {
  if (!/^\p{L}+$/u.test(token) || token.length < 6) return token;
  for (const suf of SUFFIXES) {
    if (token.endsWith(suf) && token.length - suf.length >= 4) return token.slice(0, -suf.length);
  }
  return token;
}

export function tokenize(text) {
  const out = [];
  for (const m of text.toLowerCase().matchAll(TOKEN_RE)) {
    const t = stripChars(m[0], ".-");
    if (t.length < 2 || STOPWORDS.has(t) || /^\d+$/.test(t)) continue;
    out.push(stem(t));
  }
  return out;
}

function counter(items) {
  const c = new Map();
  for (const it of items) c.set(it, (c.get(it) || 0) + 1);
  return c;
}

export class TfIdf {
  constructor(documents) {
    const n = documents.length;
    const df = new Map();
    for (const d of documents) for (const t of new Set(tokenize(d))) df.set(t, (df.get(t) || 0) + 1);
    this.idf = new Map([...df].map(([t, c]) => [t, Math.log((1 + n) / (1 + c)) + 1]));
  }
  vector(text) {
    const counts = counter(tokenize(text));
    if (!counts.size) return new Map();
    const vec = new Map();
    for (const [t, c] of counts) vec.set(t, (1 + Math.log(c)) * (this.idf.get(t) ?? 1.0));
    const norm = Math.sqrt([...vec.values()].reduce((s, v) => s + v * v, 0));
    for (const [t, v] of vec) vec.set(t, v / norm);
    return vec;
  }
  static cosine(a, b) {
    if (a.size > b.size) [a, b] = [b, a];
    let s = 0;
    for (const [t, v] of a) s += v * (b.get(t) || 0);
    return s;
  }
}

// ------------------------------------------------------------------ skills.py

const BC = DATA.boundaryChars;

function aliasPattern(alias) {
  const prefixOk = alias.endsWith("*");
  alias = alias.replace(/\*+$/, "").toLowerCase();
  const body = alias.split(" ").map(escapeRe).join("[\\s\\-]+");
  const tail = prefixOk ? `(?:[${BC}]*)` : `(?![${BC}+#])`;
  return `(?<![${BC}])${body}${tail}`;
}

const compiledCache = new Map();
function compiled(extra) {
  const key = JSON.stringify(Object.entries(extra || {}).sort((a, b) => cmp(a[0], b[0])));
  if (compiledCache.has(key)) return compiledCache.get(key);
  const lexicon = { ...DATA.skills };
  for (const [name, aliases] of Object.entries(extra || {})) {
    lexicon[name] = [...(lexicon[name] || []), ...aliases];
  }
  const out = [];
  for (const [name, aliases] of Object.entries(lexicon)) {
    const all = [...new Set([...aliases, name.toLowerCase()])].sort((a, b) => b.length - a.length);
    out.push([name, new RegExp(all.map(aliasPattern).join("|"), "i")]);
  }
  compiledCache.set(key, out);
  return out;
}

export function extractSkills(text, extra) {
  const found = new Set();
  for (const [name, pattern] of compiled(extra)) if (pattern.test(text)) found.add(name);
  return found;
}

export function canonical(skill, extra) {
  const hits = extractSkills(skill, extra);
  for (const name of hits) if (name.toLowerCase() === skill.trim().toLowerCase()) return name;
  if (hits.size === 1) return [...hits][0];
  return skill.trim();
}

// ------------------------------------------------------------------ models.py

const LINKEDIN_JOB_RE = rx(DATA.linkedinJobRe);
export const linkedinJobUrl = (id) => `https://www.linkedin.com/jobs/view/${id}/`;

function hashId(s) {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h.toString(16).padStart(8, "0");
}

/** Skapar en annons (motsvarar JobAd). */
export function makeAd(fields) {
  const ad = {
    title: (fields.title || "").trim(),
    company: (fields.company || "").trim(),
    location: (fields.location || "").trim(),
    description: fields.description || "",
    url: fields.url || "",
    source: fields.source || "manuell",
    published: fields.published || "",
    workplace_type: fields.workplace_type || "",
    title_only: !!fields.title_only,
    id: fields.id || "",
  };
  if (!ad.id) {
    const m = ad.url && LINKEDIN_JOB_RE.exec(ad.url);
    ad.id = m ? `li-${m[1]}` : "ad-" + hashId(`${ad.title.toLowerCase()}|${ad.company.toLowerCase()}|${ad.location.toLowerCase()}`);
  }
  return ad;
}

export function fullText(ad) {
  return [ad.title, ad.company, ad.location, ad.workplace_type, ad.description].filter(Boolean).join("\n");
}

// ------------------------------------------------------------------ sources/linkedin.py (inklistrad text)

const P = DATA.parse;
const META_RE = rxMatch(P.metaRe);
const FACT_RE = new RegExp(`^\\s*(${P.factKeys.join("|")})\\s*:`, "i");
const WORKPLACE_RE = rx(P.workplaceRe);
const WORKPLACE_FULL = rxFull(P.workplaceRe);
const DESCRIPTION_START = rxMatch(P.descriptionStartRe);
const SECTION_RE = rxMatch(P.sectionRe);
const NOISE_RE = rxMatch(P.noiseRe);
const LOCATION_HINT_RE = rx(P.locationHintRe);
const SEP_RE = /\s+[·•|]\s+/;

const splitParts = (ln) => ln.split(SEP_RE).map((p) => p.trim()).filter(Boolean);

/** Tolka en inklistrad annons (från LinkedIn, Platsbanken eller annan sajt). */
export function parseAdText(text, source = "linkedin") {
  const lines = splitLines(text.trim()).map((l) => l.trim()).filter(Boolean);
  if (!lines.length) return null;

  const meta = {};
  const facts = [];
  let body = [];
  lines.forEach((ln, i) => {
    const m = META_RE.exec(ln);
    const key = m ? m[1].toLowerCase() : "";
    if (m && key in P.metaKeys && i < 20) {
      const field = P.metaKeys[key];
      if (!(field in meta)) meta[field] = m[2];
      return;
    }
    if (i < 20 && FACT_RE.test(ln)) {
      facts.push(ln);
      return;
    }
    body.push(ln);
  });
  if (!body.length) body = [meta.title || ""];

  let url = meta.url || "";
  if (!url) {
    const m = LINKEDIN_JOB_RE.exec(text);
    if (m) url = linkedinJobUrl(m[1]);
    else {
      const m2 = /https?:\/\/\S+/.exec(text);
      url = m2 ? m2[0] : "";
    }
  }

  let split = Math.min(6, body.length), skip = 0;
  const head7 = body.slice(0, 7);
  for (let i = 1; i < head7.length; i++) {
    const ln = head7[i];
    if (DESCRIPTION_START.test(ln)) { split = i; skip = 1; break; }
    if (SECTION_RE.test(ln) || startsWithAny(ln, ["-", "•", "*"]) || ln.length > 90) { split = i; break; }
  }
  const header = body.slice(0, split);
  const description = body.slice(split + skip);

  const headerClean = [];
  for (const ln of header) {
    if (ln.startsWith("http")) continue;
    const parts = splitParts(ln).filter((p) => !NOISE_RE.test(p));
    if (parts.length) headerClean.push(parts.join(" · "));
  }

  let workplace = meta.workplace_type || "";
  if (!workplace) {
    const m = WORKPLACE_RE.exec(header.join(" "));
    if (m) workplace = capitalize(m[1]);
  }
  const title = meta.title || (headerClean.length ? headerClean[0] : body[0]);
  let company = meta.company || "";
  let location = meta.location || "";
  for (const ln of headerClean.filter((l) => l !== title)) {
    for (const part of splitParts(ln)) {
      if (!location && LOCATION_HINT_RE.test(part) && !WORKPLACE_FULL.test(part)) location = part;
      else if (!company && !LOCATION_HINT_RE.test(part) && !WORKPLACE_FULL.test(part) && part.length < 80) company = part;
    }
  }

  let desc = description.length ? description.join("\n") : body.slice(1).join("\n");
  if (facts.length) desc = facts.join("\n") + "\n\n" + desc;
  return makeAd({ title, company, location, description: desc, url, source, workplace_type: workplace, published: meta.published || "" });
}

// ------------------------------------------------------------------ sources/jobtech.py

/** Arbetsförmedlingens annons (JobSearch-API) -> annons. */
export function adFromJobtech(hit) {
  const addr = hit.workplace_address || {};
  const desc = (hit.description || {}).text || "";
  const low = desc.toLowerCase();
  return makeAd({
    title: hit.headline || "",
    company: (hit.employer || {}).name || "",
    location: addr.municipality || addr.region || "",
    description: desc,
    url: hit.webpage_url || (hit.application_details || {}).url || "",
    source: "arbetsformedlingen",
    published: (hit.publication_date || "").slice(0, 10),
    workplace_type: low.includes("distans") || low.includes("remote") ? "Distans/Hybrid" : "",
    id: `af-${hit.id}`,
  });
}

// ------------------------------------------------------------------ analys.py

const A = DATA.analys;
const SV_WORDS = new Set(A.svWords);
const EN_WORDS = new Set(A.enWords);
const YEARS_RE = rx(A.yearsRe, "g");
const REQUIRED_MARK = rx(A.requiredMark);
const MERIT_MARK = rx(A.meritMark);
const TASK_HEAD = rxMatch(A.taskHeadRe);
const TRAIT_RES = Object.entries(A.traits).map(([k, v]) => [k, rx(v)]);
const EMPLOYMENT = A.employment.map(([p, l]) => [rx(p), l]);
const EXTENT = A.extent.map(([p, l]) => [rx(p), l]);
const EDUCATION = A.education.map(([p, l]) => [rx(p), l]);
const SALARY = A.salary.map((p) => rx(p));
const DEADLINE = A.deadline.map((p) => rx(p));
const START = A.start.map((p) => rx(p));
const ROLLING_RE = rx(A.rollingRe);
const CLEARANCE_RE = rx(A.clearanceRe);
const LANG_CONTEXT_RE = rx(A.langContextRe);
const LICENSE_RE = rx(A.licenseRe);
const LANG_RES = Object.entries(A.languages).map(([lang, p]) => [lang, new RegExp(`(?<![a-zåäö])(?:${toSrc(p)})(?![a-zåäö])`)]);
export const LANGUAGE_NAMES = Object.keys(A.languages);

export function detectLanguage(text) {
  const low = text.toLowerCase();
  const words = low.match(/[a-zåäö]+/g) || [];
  const sv = words.filter((w) => SV_WORDS.has(w)).length + (3 * [...low].filter((c) => "åäö".includes(c)).length) / 10;
  const en = words.filter((w) => EN_WORDS.has(w)).length;
  if (sv === 0 && en === 0) return "okänt";
  return sv >= en ? "svenska" : "engelska";
}

export function requiredYears(text) {
  const years = [];
  for (const m of text.matchAll(YEARS_RE)) {
    const raw = m[1].toLowerCase();
    const val = /^\d+$/.test(raw) ? parseInt(raw, 10) : A.numberWords[raw];
    if (val && val > 0 && val <= 25) years.push(val);
  }
  return years.length ? Math.max(...years) : null;
}

function first(patterns, text) {
  for (const p of patterns) {
    const m = p.exec(text);
    if (m) return stripChars(m[1].replace(/\s+/g, " ").trim(), " .,:;");
  }
  return "";
}

export function extractTraits(text) {
  return TRAIT_RES.filter(([, r]) => r.test(text)).map(([k]) => k);
}

export function normalizeTraitList(values) {
  const out = [];
  for (const v of values) {
    const hits = extractTraits(v);
    out.push(...(hits.length ? hits : [capitalize(v.trim())]));
  }
  return [...new Set(out)];
}

function sentences(text) {
  const out = [];
  for (const line of splitLines(text)) out.push(...line.split(/(?<=[.!?])\s+/).filter((s) => s.trim()));
  return out;
}

function tasks(description) {
  const lines = splitLines(description).map((l) => l.trim()).filter(Boolean);
  const out = [];
  let active = false;
  for (const ln of lines) {
    if (TASK_HEAD.test(ln) && ln.length < 70) { active = true; continue; }
    if (active) {
      const isBullet = startsWithAny(ln, ["-", "•", "*"]);
      if (!isBullet && ln.length < 45 && !(ln.endsWith(".") || ln.endsWith(","))) break;
      out.push(ln.replace(/^[-•* ]+/, "").trim());
    }
    if (out.length >= 6) break;
  }
  return out;
}

export function analyzeAd(ad) {
  const text = fullText(ad);
  const desc = ad.description;
  const a = {
    language: detectLanguage(desc || ad.title),
    employment: EMPLOYMENT.filter(([r]) => r.test(text)).map(([, l]) => l),
    extent: (EXTENT.find(([r]) => r.test(text)) || [null, ""])[1],
    salary: first(SALARY, text),
    deadline: first(DEADLINE, text),
    start: "",
    education: [],
    years: null,
    languages_required: [],
    languages_merit: [],
    drivers_license: "",
    security_clearance: false,
    traits: [],
    tasks: [],
  };
  if (!a.deadline && ROLLING_RE.test(text)) a.deadline = "Löpande urval – sök snart!";
  a.start = first(START, text);
  a.education = EDUCATION.filter(([r]) => r.test(text)).map(([, l]) => l);
  a.years = requiredYears(desc);
  a.security_clearance = CLEARANCE_RE.test(text);

  for (const sent of sentences(desc)) {
    const low = sent.toLowerCase();
    const isMerit = MERIT_MARK.test(sent);
    const isReq = REQUIRED_MARK.test(sent);
    for (const [lang, r] of LANG_RES) {
      if (r.test(low) && LANG_CONTEXT_RE.test(low)) {
        const target = isMerit && !isReq ? a.languages_merit : a.languages_required;
        if (!a.languages_required.includes(lang) && !a.languages_merit.includes(lang)) target.push(lang);
      }
    }
    if (LICENSE_RE.test(low)) a.drivers_license = isMerit && !isReq ? "Meriterande" : "Krav";
  }
  a.traits = extractTraits(desc);
  a.tasks = tasks(desc);
  return a;
}

/** Motsvarar AdAnalysis.facts() */
export function analysisFacts(a) {
  const rows = [
    ["Språk i annonsen", a.language],
    ["Anställning", a.employment.join(", ")],
    ["Omfattning", a.extent],
    ["Lön", a.salary],
    ["Tillträde", a.start],
    ["Sista ansökningsdag", a.deadline],
    ["Utbildning", a.education.join(", ")],
    ["Erfarenhet", a.years ? `minst ${a.years} år` : ""],
    ["Språkkrav", a.languages_required.join(", ")],
    ["Meriterande språk", a.languages_merit.join(", ")],
    ["Körkort", a.drivers_license],
    ["Säkerhetsprövning", a.security_clearance ? "Ja" : ""],
    ["Eftersökta egenskaper", a.traits.join(", ")],
  ];
  return rows.filter(([, v]) => v);
}

export function applicationTips(analysis, result, profile, profileTraits) {
  const tips = [];
  if (result) {
    const top = result.matched_skills.filter((s) => !LANGUAGE_NAMES.includes(s)).slice(0, 5);
    if (top.length) tips.push("Lyft fram i CV/personligt brev: " + top.join(", "));
    if (result.missing_required.length) tips.push("Förklara hur du kompenserar för saknade krav: " + result.missing_required.join(", "));
  }
  if (analysis.traits.length) {
    const mine = analysis.traits.filter((t) => profileTraits && profileTraits.includes(t));
    if (mine.length) tips.push("Ge konkreta exempel på att du är " + mine.map((t) => t.toLowerCase()).join(", "));
    else tips.push("Annonsen betonar: " + analysis.traits.slice(0, 4).map((t) => t.toLowerCase()).join(", ") + " – visa det med exempel");
  }
  if (analysis.language === "engelska") tips.push("Annonsen är på engelska – skriv ansökan på engelska");
  if (analysis.deadline) tips.push(`Sista ansökningsdag: ${analysis.deadline}`);
  if (profile && analysis.drivers_license === "Krav" && !("B-körkort" in profile.skills)) tips.push("Körkort krävs – kontrollera att du uppfyller det");
  if (analysis.security_clearance) tips.push("Tjänsten kräver säkerhetsprövning");
  return tips;
}

// ------------------------------------------------------------------ matcher.py

const M = DATA.matcher;
const [W_SKILLS, W_TEXT, W_TITLE, W_LOCATION] = M.weights;
const REQUIRED_HEAD = rx(M.requiredHeadRe);
const MERIT_HEAD = rx(M.meritHeadRe);
const OTHER_HEAD = rx(M.otherHeadRe);
const INLINE_REQUIRED = rx(M.inlineRequiredRe);
const INLINE_MERIT = rx(M.inlineMeritRe);
const TITLE_EMPLOYER = rx(M.titleEmployerRe);
const TITLE_TR = Object.entries(M.titleTranslations)
  .sort((a, b) => b[0].length - a[0].length)
  .map(([en, sv]) => [new RegExp(`(?<![a-zåäö])${escapeRe(en)}(?![a-zåäö])`, "g"), sv]);

const titleCore = (t) => t.replace(TITLE_EMPLOYER, "");
const union = (...sets) => new Set(sets.flatMap((s) => [...s]));
const minus = (a, ...bs) => new Set([...a].filter((x) => !bs.some((b) => b.has(x))));
const inter = (a, b) => new Set([...a].filter((x) => b.has(x)));

export function classifyAdSkills(ad, extra) {
  const required = new Set(), merit = new Set(), other = new Set();
  const buckets = { required, merit, other };
  let mode = "other";
  for (const line of splitLines(ad.description)) {
    const stripped = line.trim();
    if (!stripped) continue;
    const isHeading = stripped.length < 70 && !startsWithAny(stripped, ["-", "•", "*"]) &&
      !stripped.endsWith(".") && extractSkills(stripped, extra).size === 0;
    if (isHeading) {
      if (MERIT_HEAD.test(stripped)) { mode = "merit"; continue; }
      if (OTHER_HEAD.test(stripped)) { mode = "other"; continue; }
      if (REQUIRED_HEAD.test(stripped)) { mode = "required"; continue; }
    }
    for (const sentence of stripped.split(/(?<=[.!?;])\s+/)) {
      const found = extractSkills(sentence, extra);
      if (!found.size) continue;
      const target = INLINE_MERIT.test(sentence) ? merit : INLINE_REQUIRED.test(sentence) ? required : buckets[mode];
      for (const s of found) target.add(s);
    }
  }
  for (const s of extractSkills(titleCore(ad.title), extra)) required.add(s);
  let m2 = minus(merit, required);
  let o2 = minus(other, required, m2);
  if (ad.title_only || !ad.description) o2 = union(o2, minus(extractSkills(fullText(ad), extra), required, m2));
  return [required, m2, o2];
}

// difflib.SequenceMatcher(None, a, b).ratio() utan autojunk (titlar < 200 tecken)
export function seqRatio(a, b) {
  const la = a.length, lb = b.length;
  if (la + lb === 0) return 1.0;
  const b2j = new Map();
  for (let j = 0; j < lb; j++) {
    if (!b2j.has(b[j])) b2j.set(b[j], []);
    b2j.get(b[j]).push(j);
  }
  const longest = (alo, ahi, blo, bhi) => {
    let besti = alo, bestj = blo, bestsize = 0;
    let j2len = new Map();
    for (let i = alo; i < ahi; i++) {
      const next = new Map();
      for (const j of b2j.get(a[i]) || []) {
        if (j < blo) continue;
        if (j >= bhi) break;
        const k = (j2len.get(j - 1) || 0) + 1;
        next.set(j, k);
        if (k > bestsize) { besti = i - k + 1; bestj = j - k + 1; bestsize = k; }
      }
      j2len = next;
    }
    while (besti > alo && bestj > blo && a[besti - 1] === b[bestj - 1]) { besti--; bestj--; bestsize++; }
    while (besti + bestsize < ahi && bestj + bestsize < bhi && a[besti + bestsize] === b[bestj + bestsize]) bestsize++;
    return [besti, bestj, bestsize];
  };
  let matches = 0;
  const queue = [[0, la, 0, lb]];
  while (queue.length) {
    const [alo, ahi, blo, bhi] = queue.pop();
    const [i, j, k] = longest(alo, ahi, blo, bhi);
    if (k) {
      matches += k;
      if (alo < i && blo < j) queue.push([alo, i, blo, j]);
      if (i + k < ahi && j + k < bhi) queue.push([i + k, ahi, j + k, bhi]);
    }
  }
  return (2.0 * matches) / (la + lb);
}

function titleVariants(title) {
  const t = normalize(titleCore(title));
  let sv = t;
  for (const [r, swe] of TITLE_TR) sv = sv.replace(r, swe);
  return new Set([t, sv, sv.replace(/ /g, "")]);
}

export function titleScore(adTitle, desired) {
  if (!desired.length) return 0.5;
  const adVariants = titleVariants(adTitle);
  let best = 0.0;
  for (const d of desired) {
    for (const dv of titleVariants(d)) {
      const dTokens = new Set(tokenize(dv));
      for (const av of adVariants) {
        const aTokens = new Set(tokenize(av));
        const contains = av.includes(dv) ? 1.0 : 0.0;
        const overlap = dTokens.size ? inter(dTokens, aTokens).size / dTokens.size : 0.0;
        const ratio = seqRatio(dv, av);
        let partial = 0.0;
        outer: for (const dt of dTokens) for (const t of aTokens) {
          if (dt.length >= 5 && (t.includes(dt) || dt.includes(t))) { partial = 0.7; break outer; }
        }
        best = Math.max(best, contains, overlap, ratio, partial);
      }
    }
  }
  return Math.min(best, 1.0);
}

function locationScore(ad, profile) {
  const text = normalize(`${ad.location} ${ad.workplace_type}`);
  const remote = ["distans", "remote", "hybrid"].some((w) => text.includes(w));
  if (profile.remote_ok && remote) return [1.0, "Distans/hybrid möjligt"];
  if (!profile.locations.length) return [0.7, null];
  if (!ad.location) return [0.6, null];
  for (const loc of profile.locations) if (text.includes(normalize(loc))) return [1.0, `Ort matchar (${loc})`];
  return [0.2, null];
}

/** Poängsätt och sortera annonser mot profilen (bäst först). */
export function matchAds(profile, ads, extra) {
  if (!ads.length) return [];
  extra = extra || profile.extra_lexicon || {};
  const tfidf = new TfIdf([profile.cv_text, ...ads.map(fullText)]);
  const skillNames = Object.keys(profile.skills);
  const cvVec = tfidf.vector(profile.cv_text + "\n" + skillNames.join(" ") + " " + profile.desired_titles.join(" "));
  const profileSkills = new Set(skillNames);
  const exclude = profile.exclude_keywords.map(normalize);
  const results = [];

  for (const ad of ads) {
    const [required, merit, other] = classifyAdSkills(ad, extra);
    const all = union(required, merit, other);
    const weight = (s, base) => base * ((profile.skills[s] ?? 1.0) > 1.0 ? 1.5 : 1.0);
    const sumW = (set, base) => [...set].reduce((acc, s) => acc + weight(s, base), 0);
    const total = sumW(required, 2.0) + sumW(merit, 0.75) + sumW(other, 1.0);
    const got = sumW(inter(required, profileSkills), 2.0) + sumW(inter(merit, profileSkills), 0.75) + sumW(inter(other, profileSkills), 1.0);
    let skill = 0.4;
    if (total) {
      const confidence = Math.min(1.0, all.size / 4);
      skill = (got / total) * confidence + 0.4 * (1 - confidence);
    }
    const cos = TfIdf.cosine(cvVec, tfidf.vector(fullText(ad)));
    const text = Math.min(1.0, cos / 0.3);
    const title = titleScore(ad.title, profile.desired_titles);
    const [loc, locReason] = locationScore(ad, profile);
    const raw = ad.title_only
      ? 0.3 * skill + 0.1 * text + 0.45 * title + 0.15 * loc
      : W_SKILLS * skill + W_TEXT * text + W_TITLE * title + W_LOCATION * loc;

    const reasons = [], warnings = [];
    const matched = [...inter(all, profileSkills)].sort((a, b) => (required.has(a) === required.has(b) ? cmp(a, b) : required.has(a) ? -1 : 1));
    const missingReq = sortStr(minus(required, profileSkills));
    const missingOther = sortStr(minus(union(merit, other), profileSkills));
    if (matched.length) reasons.push(`Du har ${matched.length} av ${all.size} efterfrågade kompetenser`);
    if (title >= 0.75 && profile.desired_titles.length) reasons.push("Titeln matchar dina önskade roller");
    if (locReason) reasons.push(locReason);
    const important = matched.filter((s) => (profile.skills[s] ?? 1.0) > 1.0);
    if (important.length) reasons.push("Dina nyckelkompetenser efterfrågas: " + important.join(", "));

    let penalty = 0.0;
    const full = normalize(fullText(ad));
    const hits = exclude.filter((x) => x && new RegExp(`(?<![a-zåäö])${escapeRe(x)}`).test(full));
    if (hits.length) { penalty += 0.35; warnings.push("Innehåller uteslutna ord: " + hits.join(", ")); }
    const analysis = analyzeAd(ad);
    const reqYears = analysis.years;
    if (reqYears && profile.years_experience != null && reqYears > profile.years_experience + 1) {
      penalty += Math.min(0.25, 0.06 * (reqYears - profile.years_experience));
      warnings.push(`Kräver ${reqYears} års erfarenhet (du har ${profile.years_experience})`);
    }
    if (missingReq.length) warnings.push("Saknade krav: " + missingReq.join(", "));
    const traitHits = analysis.traits.filter((t) => profile.traits.includes(t));
    if (traitHits.length) reasons.push("Dina egenskaper efterfrågas: " + traitHits.map((t) => t.toLowerCase()).join(", "));
    if (analysis.languages_required.includes("Svenska") && !profileSkills.has("Svenska")) warnings.push("Kräver svenska");
    if (analysis.security_clearance) warnings.push("Kräver säkerhetsprövning");
    if (ad.title_only) warnings.push("Endast titel känd – öppna annonsen och spara texten för exaktare matchning");

    const score = pyRound(Math.max(0, Math.min(1, raw - penalty)) * 100);
    const result = {
      ad, score, skill_score: skill, text_score: text, title_score: title, location_score: loc,
      matched_skills: matched, missing_required: missingReq, missing_other: missingOther,
      reasons, warnings, analysis, tips: [],
      required: sortStr(required), merit: sortStr(merit), other: sortStr(other),
    };
    result.tips = applicationTips(analysis, result, profile, profile.traits);
    results.push(result);
  }
  results.sort((a, b) => b.score - a.score);
  return results;
}

// ------------------------------------------------------------------ marknadsanalys (analys.market_summary)

export function marketSummary(results, profile) {
  const skillCount = new Map(), gapCount = new Map(), traitCount = new Map(), langs = new Map(), emp = new Map();
  const inc = (m, k, n = 1) => m.set(k, (m.get(k) || 0) + n);
  const years = [];
  let n = 0;
  for (const r of results) {
    if (r.ad.title_only) continue;
    n++;
    for (const s of new Set([...r.matched_skills, ...r.missing_required, ...r.missing_other])) inc(skillCount, s);
    for (const s of r.missing_required) inc(gapCount, s, 2);
    for (const s of new Set(r.missing_other)) inc(gapCount, s);
    const an = r.analysis;
    if (an) {
      for (const t of an.traits) inc(traitCount, t);
      inc(langs, an.language);
      for (const e of an.employment.length ? an.employment : ["Ej angivet"]) inc(emp, e);
      if (an.years) years.push(an.years);
    }
  }
  for (const s of Object.keys(profile.skills)) gapCount.delete(s);
  const top = (m, k) => [...m].sort((a, b) => b[1] - a[1]).slice(0, k);
  years.sort((a, b) => a - b);
  return {
    n_ads: n,
    top_skills: top(skillCount, 12),
    top_gaps: top(gapCount, 8),
    top_traits: top(traitCount, 8),
    languages: top(langs, 10),
    employment: top(emp, 10),
    median_years: years.length ? years[Math.floor(years.length / 2)] : null,
  };
}

// ------------------------------------------------------------------ profile.py (från formulär i stället för TOML)

const asList = (v) => (v == null ? [] : Array.isArray(v) ? v.map(String) : String(v).split(/[,\n]/))
  .map((s) => s.trim()).filter(Boolean);

/**
 * Bygg profil från inställningar:
 * { name, cvText, titles, locations, remoteOk, years, traits, extra, important, ignore, exclude, synonyms }
 * Listor får vara arrayer eller kommaseparerade strängar. synonyms: { "Looker": ["looker", "looker studio"] }
 */
export function buildProfile(settings) {
  const s = settings || {};
  const extra = {};
  for (const [name, aliases] of Object.entries(s.synonyms || {})) extra[name] = asList(aliases);
  const cvText = s.cvText || "";
  const skills = {};
  for (const sk of extractSkills(cvText, extra)) skills[sk] = 1.0;
  for (const raw of [...asList(s.extra), ...asList(s.important)]) {
    const name = canonical(raw, extra);
    if (!extractSkills(name, extra).has(name) && !(name in extra)) extra[name] = [name.toLowerCase()];
    if (!(name in skills)) skills[name] = 1.0;
  }
  for (const raw of asList(s.important)) skills[canonical(raw, extra)] = 2.0;
  for (const raw of asList(s.ignore)) delete skills[canonical(raw, extra)];
  const traitsIn = asList(s.traits);
  const years = s.years === "" || s.years == null ? null : Number(s.years);
  return {
    name: s.name || "",
    cv_text: cvText,
    skills,
    desired_titles: asList(s.titles),
    locations: asList(s.locations),
    remote_ok: s.remoteOk !== false,
    years_experience: Number.isFinite(years) ? years : null,
    traits: traitsIn.length ? normalizeTraitList(traitsIn) : extractTraits(cvText),
    exclude_keywords: asList(s.exclude),
    extra_lexicon: extra,
  };
}
