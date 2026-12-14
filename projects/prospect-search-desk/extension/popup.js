const API = "https://prospect-search-desk.demo.tanglement.ai";
const out = document.getElementById("out");

function readProfile() {
  const text = (sel) => document.querySelector(sel)?.textContent?.trim() ?? "";
  return { name: text("h1"), company: text("[data-company], .company") };
}

async function main() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const [{ result }] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: readProfile });
  const res = await fetch(`${API}/api/match`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(result) });
  const m = await res.json();
  out.textContent = "";
  const line = (t, cls) => { const d = document.createElement("div"); d.textContent = t; if (cls) d.className = cls; out.append(d); };
  if (!m.contact) return line(`No match: ${m.reason}`);
  line(`${m.contact.name}, ${m.contact.title}`, "b");
  line(`${m.contact.company} (${m.contact.industry}, ${m.contact.state})`);
  line(`Email ${m.contact.email}, verified ${m.contact.verifiedDaysAgo} days ago`);
  line(`Confidence ${m.confidence}: ${m.reason}`);
}

main().catch((e) => { out.textContent = `Could not match: ${e.message}`; });
