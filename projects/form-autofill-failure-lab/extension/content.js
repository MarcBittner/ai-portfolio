const API = "https://form-autofill-failure-lab.demo.tanglement.ai";
const norm = s => s.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

function labelOf(el) {
  const l = el.labels && el.labels[0];
  return norm((l && l.textContent) || el.getAttribute("aria-label") || el.placeholder || el.name || "");
}

async function run(profile) {
  const { synonyms } = await (await fetch(`${API}/api/ruleset`)).json();
  for (const el of document.querySelectorAll("input,select,textarea")) {
    const text = labelOf(el);
    const key = Object.keys(synonyms).find(k => synonyms[k].some(w => text === w));
    if (key && profile[key] && !el.value) el.value = profile[key];
  }
}
chrome.storage.local.get("profile", ({ profile }) => profile && run(profile));
