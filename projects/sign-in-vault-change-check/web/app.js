"use strict";
const $ = (id) => document.getElementById(id);
const BADGES = { way: ["◆", "Way in"], cut: ["✕", "Cut off"], fine: ["✓", "Fine"], unknown: ["?", "Cannot be told"] };
const WORDS = [
  [/private_endpoint|private endpoint|private_dns_zone_group/i, "Private endpoint", "a private network address for the vault, inside your own network."],
  [/privatedns|private_dns|private DNS/i, "Private DNS zone", "the private address book that turns the vault's name into that private address. Only linked networks read it."],
  [/virtualNetworkSubnetId|virtual_network_subnet_id|subnet/i, "Subnet", "a slice of a private network that a service is plugged into."],
  [/peer/i, "Peering", "a connection between two private networks."],
  [/public_network_access|publicNetworkAccess/i, "Public network access", "whether the vault answers callers from the internet."],
  [/role_definition_name|roleDefinitionId|Owner|Contributor/, "Role", "a named set of permissions given to one identity at one place."],
  [/\bOwner\b|8e3af657/, "Owner", "may do everything, including giving others any permission."],
  [/Contributor|b24988ac/, "Contributor", "may build and change things, but may not give permissions."],
  [/Role Based Access Control Administrator|f58310d9/, "Role Based Access Control Administrator", "may give out permissions; a condition can limit which ones."],
  [/condition:/, "Condition", "a rule on a role that limits what it may hand out."],
  [/subscription/, "Subscription", "a unit of an Azure account that holds the resource groups."],
  [/resource group|resourceGroup/, "Resource group", "a folder of related Azure resources."],
  [/pipeline|vmImage/i, "Pipeline", "the automated job that releases changes."],
  [/vmImage|pool/, "Agent pool", "the machines on which the pipeline runs."],
];
const TOUR = [
  "Step 1 of 4: press Check this change.",
  "Step 2 of 4: press a row to see the line that decides it.",
  "Step 3 of 4: choose Closed in a hurry under The change, then check it.",
  "Step 4 of 4: choose Closed properly and check it. The release order appears below.",
];
let step = 0;
let pressed = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function tour(done) {
  if (done !== undefined && done === step) step += 1;
  $("tour").hidden = step >= TOUR.length;
  $("tour-text").textContent = TOUR[step] || "";
}

function badge(state) {
  const [shape, word] = BADGES[state];
  const node = el("span", undefined, "badge");
  const mark = el("i");
  mark.setAttribute("aria-hidden", "true");
  mark.append(el("span", shape));
  node.append(mark, document.createTextNode(word));
  return node;
}

function diffBlock(lines) {
  const pre = el("pre");
  for (const line of lines) {
    const kind = line.startsWith("@@") ? "at" : line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : "same";
    pre.append(el("span", line.startsWith("@@") ? "In " + line.slice(3) : line || " ", kind));
  }
  return pre;
}

function detail(row) {
  const box = el("div", undefined, "detail");
  if (row.detail) box.append(el("p", row.detail));
  if (row.evidence.length) box.append(el("p", row.evidence.length > 1 ? "The lines that decide it" : "The line that decides it", "title"));
  for (const piece of row.evidence) {
    box.append(el("div", `${piece.file}, line ${piece.line}`, "where"));
    box.append(el("pre", piece.text));
    if (piece.note) box.append(el("p", piece.note, "small"));
  }
  for (const fix of [row.fix, ...(row.more_fixes || [])]) {
    if (!fix) continue;
    box.append(el("p", fix.file ? `The fix: ${fix.file}` : "The fix", "title"));
    if (fix.diff.length) box.append(diffBlock(fix.diff));
    if (fix.caution) box.append(el("p", fix.caution, "small"));
  }
  const seen = box.textContent;
  const found = WORDS.filter(([pattern]) => pattern.test(seen));
  if (found.length) {
    const words = el("div", undefined, "words");
    words.append(el("div", "Words used here", "title"));
    for (const [, term, meaning] of found) words.append(el("div", `${term}: ${meaning}`));
    box.append(words);
  }
  return box;
}

function row(item) {
  const li = el("li", undefined, `row ${item.state}`);
  const button = el("button");
  button.type = "button";
  button.setAttribute("aria-expanded", "false");
  const name = item.title || `${item.name}: ${item.does}`;
  button.append(badge(item.state), el("span", name, "title"), el("span", item.reason, "reason"));
  const more = el("span", "Show the line and the fix", "more");
  if (!item.fix) more.textContent = "Show the lines";
  button.append(more);
  button.addEventListener("click", () => {
    const open = button.getAttribute("aria-expanded") === "true";
    button.setAttribute("aria-expanded", String(!open));
    if (open) li.querySelector(".detail").remove();
    else {
      li.append(detail(item));
      tour(1);
    }
  });
  li.append(button);
  return li;
}

function plain(state, text) {
  const li = el("li", undefined, `row plain ${state}`);
  li.append(badge(state), el("span", text));
  return li;
}

function differences(list) {
  const box = $("differences");
  box.replaceChildren();
  if (!list.length) return;
  const more = el("details");
  more.append(el("summary", `What Azure holds that the code does not say (${list.length})`));
  const wrap = el("div", undefined, "box");
  const table = el("table");
  const head = el("tr");
  for (const title of ["What", "Setting", "In the code", "In Azure"]) head.append(el("th", title));
  table.append(head);
  for (const item of list) {
    const tr = el("tr");
    for (const value of [item.what, item.setting, item.code, item.live]) tr.append(el("td", value));
    table.append(tr);
  }
  wrap.append(table);
  more.append(wrap);
  box.append(more);
}

function counted(count) {
  const h = count.hand;
  $("count").textContent = `Checked against ${h.total} changes with answers written by hand first: ${h.right} right. ` +
    `Dangerous ones let through: ${h.let_through}. Good ones stopped: ${h.stopped}.`;
  const x = count.helper_first;
  const now = count.helper;
  $("count-helper").textContent =
    `And ${x.total} more, written by a helper that never saw the checker, first run: ${x.right} right. ` +
    `Dangerous ones let through: ${x.let_through}. Good ones stopped: ${x.stopped}. ` +
    (now.right > x.right ? `After a repair: ${now.right} right.` : "");
}

function show(result) {
  $("headline").textContent = result.headline;
  counted(result.count);
  differences(result.differences);
  const live = result.change === "live";
  $("strangers-title").textContent = live ? "Strangers, as it is live today" : "Strangers";
  $("services-title").textContent = live ? "Our own services, after the code is put back" : "Our own services";
  const strangers = [...result.strangers, ...result.strangers_unknown].map(row);
  if (!strangers.length) strangers.push(plain("fine", "No way in for strangers in what was planned."));
  $("strangers").replaceChildren(...strangers);
  $("services").replaceChildren(...result.services.map(row));
  $("order-box").hidden = !result.order.length;
  $("order").replaceChildren(...result.order.map((item) => {
    const li = el("li", item.title);
    li.append(el("div", `${item.file}, line ${item.line}`, "where"), el("div", `Way back: ${item.back}`, "small"));
    return li;
  }));
  $("result").hidden = false;
  $("headline").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function check() {
  const change = $("change").value;
  const mine = ++pressed;
  $("check").disabled = true;
  try {
    const response = await fetch("api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ change }),
    });
    if (!response.ok) throw new Error(String(response.status));
    const result = await response.json();
    if (mine !== pressed) return;
    show(result);
    if (change === "first-draft") tour(0);
    if (change === "closed-in-a-hurry") tour(2);
    if (change === "closed-properly") tour(3);
  } catch {
    if (mine !== pressed) return;
    $("result").hidden = false;
    $("headline").textContent = "The check did not answer. Nothing counts as fine. Press Check this change again.";
    for (const id of ["count", "count-helper"]) $(id).textContent = "";
    for (const id of ["differences", "strangers", "services", "order"]) $(id).replaceChildren();
    $("order-box").hidden = true;
  } finally {
    $("check").disabled = false;
  }
}

function clear() {
  pressed += 1;
  $("result").hidden = true;
  $("live-note").hidden = $("change").value !== "live";
}

$("check").addEventListener("click", check);
$("change").addEventListener("change", clear);
$("tour-close").addEventListener("click", () => { step = TOUR.length; tour(); });
$("reset").addEventListener("click", () => {
  $("change").value = "first-draft";
  step = 0;
  clear();
  tour();
  window.scrollTo(0, 0);
});
clear();
tour();
