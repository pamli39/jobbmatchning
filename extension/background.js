// Bakgrundsskript: öppnar sidopanelen och visar matchningspoäng på ikonen.

import { adFromLinkedIn } from "./adsource.js";
import { buildProfile, matchAds } from "./engine/engine.js";

// Chrome/Edge: sidopanel. Safari m.fl. saknar sidePanel – där används en popup.
if (chrome.sidePanel && chrome.sidePanel.setPanelBehavior) {
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => {});
} else if (chrome.action && chrome.action.setPopup) {
  chrome.action.setPopup({ popup: "app.html?popup=1" });
}

async function badgeFor(tabId, payload) {
  const { settings } = await chrome.storage.local.get("settings");
  const ad = adFromLinkedIn(payload);
  if (!settings || !settings.cvText || !ad) {
    await chrome.action.setBadgeText({ tabId, text: "" });
    return;
  }
  const [r] = matchAds(buildProfile(settings), [ad]);
  const color = r.score >= 65 ? "#127a3e" : r.score >= 45 ? "#8a5a00" : "#6b7280";
  await chrome.action.setBadgeBackgroundColor({ tabId, color });
  await chrome.action.setBadgeText({ tabId, text: String(r.score) });
}

chrome.runtime.onMessage.addListener((msg, sender) => {
  if (msg && msg.type === "jobbmatchning:adChanged" && sender.tab) {
    badgeFor(sender.tab.id, msg.ad).catch(() => {});
  }
});
