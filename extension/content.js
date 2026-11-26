// Innehållsskript för LinkedIn: läser den jobbannons du har öppen.
// Körs bara när du tittar på LinkedIn Jobb och läser bara den annons som visas –
// inga sidor hämtas automatiskt och inget skickas till någon server.

(() => {
  const TITLE = [
    ".job-details-jobs-unified-top-card__job-title",
    ".jobs-unified-top-card__job-title",
    ".top-card-layout__title",
    ".jobs-details h1",
    "main h1",
  ];
  const COMPANY = [
    ".job-details-jobs-unified-top-card__company-name",
    ".jobs-unified-top-card__company-name",
    ".topcard__org-name-link",
    ".jobs-details a[href*='/company/']",
  ];
  const PRIMARY = [
    ".job-details-jobs-unified-top-card__primary-description-container",
    ".job-details-jobs-unified-top-card__tertiary-description-container",
    ".jobs-unified-top-card__primary-description",
    ".topcard__flavor-row",
  ];
  const INSIGHTS = [
    ".job-details-preferences-and-skills",
    ".job-details-jobs-unified-top-card__job-insight",
    ".jobs-unified-top-card__job-insight",
    ".description__job-criteria-list",
  ];
  const DESCRIPTION = [
    "#job-details",
    ".jobs-description__content",
    ".jobs-description-content__text",
    ".jobs-box__html-content",
    ".show-more-less-html__markup",
    ".description__text",
  ];

  const BLOCK = /^(P|DIV|LI|UL|OL|H[1-6]|BR|SECTION|ARTICLE|TR|TABLE|SPAN-BLOCK)$/;

  /** Text med radbrytningar för block och "- " före listpunkter (fungerar även för dolda delar). */
  function blockText(root) {
    const out = [];
    let line = "";
    const flush = () => {
      const t = line.replace(/[ \t ]+/g, " ").trim();
      if (t) out.push(t);
      line = "";
    };
    const walk = (node) => {
      if (node.nodeType === Node.TEXT_NODE) {
        line += node.nodeValue;
        return;
      }
      if (node.nodeType !== Node.ELEMENT_NODE) return;
      const tag = node.tagName;
      if (tag === "SCRIPT" || tag === "STYLE" || tag === "BUTTON" || tag === "svg") return;
      const block = BLOCK.test(tag);
      if (block) flush();
      if (tag === "LI") line += "- ";
      for (const child of node.childNodes) walk(child);
      if (block) flush();
    };
    walk(root);
    flush();
    return out.join("\n");
  }

  const first = (sels, root = document) => {
    for (const s of sels) {
      const el = root.querySelector(s);
      if (el && el.textContent.trim()) return el;
    }
    return null;
  };
  const clean = (s) => (s || "").replace(/\s+/g, " ").trim();

  function jobId() {
    const u = new URL(location.href);
    const fromParam = u.searchParams.get("currentJobId");
    if (fromParam) return fromParam;
    const m = location.pathname.match(/\/jobs\/view\/(?:[^/]*-)?(\d{6,})/);
    return m ? m[1] : null;
  }

  function extract() {
    const id = jobId();
    const titleEl = first(TITLE);
    const descEl = first(DESCRIPTION);
    const primary = first(PRIMARY);
    const insights = [...document.querySelectorAll(INSIGHTS.join(","))].map((e) => clean(e.textContent)).filter(Boolean);
    return {
      ok: !!(titleEl && descEl),
      jobId: id,
      url: id ? `https://www.linkedin.com/jobs/view/${id}/` : location.href,
      title: clean(titleEl && titleEl.textContent),
      company: clean(first(COMPANY) && first(COMPANY).textContent),
      primary: clean(primary && primary.textContent),
      insights: insights.slice(0, 4),
      description: descEl ? blockText(descEl).replace(/^(om jobbet|about the job)\s*\n/i, "") : "",
      // Reserv om LinkedIn har ändrat sidans uppbyggnad
      fallbackText: titleEl && descEl ? "" : blockText(document.querySelector("main") || document.body).slice(0, 20000),
    };
  }

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg && msg.type === "jobbmatchning:getAd") sendResponse(extract());
  });

  // Meddela tillägget när du byter annons (LinkedIn byter innehåll utan att ladda om sidan)
  let lastKey = "";
  setInterval(() => {
    const id = jobId();
    const descEl = first(DESCRIPTION);
    const key = `${id}|${descEl ? descEl.textContent.length : 0}`;
    if (id && descEl && key !== lastKey) {
      lastKey = key;
      chrome.runtime.sendMessage({ type: "jobbmatchning:adChanged", ad: extract() }).catch(() => {});
    }
  }, 1500);
})();
