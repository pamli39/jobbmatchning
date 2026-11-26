// Kör JS-motorn på indata från Python-testet (JSON på stdin) och skriver resultat som JSON.
import { readFileSync } from "node:fs";
import * as E from "../../extension/engine/engine.js";

const input = JSON.parse(readFileSync(0, "utf-8"));
const out = { parsed: [], results: [], profileFromSettings: null, years: {}, langs: {} };

for (const chunk of input.texts) {
  const ad = E.parseAdText(chunk);
  out.parsed.push(ad && { title: ad.title, company: ad.company, location: ad.location, workplace_type: ad.workplace_type,
    url: ad.url, published: ad.published, description: ad.description });
}
const ads = input.ads.map((a) => E.makeAd(a));
for (const r of E.matchAds(input.profile, ads, input.profile.extra_lexicon)) {
  out.results.push({
    id: r.ad.id, score: r.score, required: r.required, merit: r.merit, other: r.other,
    matched: r.matched_skills, missing_required: r.missing_required, missing_other: r.missing_other,
    reasons: r.reasons, warnings: r.warnings, tips: r.tips, facts: E.analysisFacts(r.analysis), tasks: r.analysis.tasks,
    title_score: r.title_score, text_score: r.text_score, skill_score: r.skill_score,
  });
}
const p = E.buildProfile(input.settings);
out.profileFromSettings = { skills: p.skills, traits: p.traits, extra: p.extra_lexicon };
for (const s of input.yearSentences) out.years[s] = E.requiredYears(s);
for (const s of input.langSentences) out.langs[s] = E.detectLanguage(s);
process.stdout.write(JSON.stringify(out));
