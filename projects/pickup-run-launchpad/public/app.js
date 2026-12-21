const SAMPLE = `12/5/26, 9:14 AM - Messages and calls are end-to-end encrypted.
12/5/26, 9:15 AM - Dre: Run Sat 9am at Rosemont Park, who's in
12/5/26, 9:16 AM - Dre: im in
12/5/26, 9:17 AM - Kay: I'm out this week
12/5/26, 9:18 AM - Tomas: count me in
12/5/26, 9:19 AM - Mike: in
12/5/26, 9:20 AM - Priya: im in, bringing a ball
12/6/26, 7:00 PM - Kay: sat 9 again?
12/6/26, 7:01 PM - Kay: in
12/6/26, 7:02 PM - Dre added Jo
12/6/26, 7:03 PM - Jo: down, text me 310-555-0142
12/12/26, 8:00 AM - Mike: can't make it today
12/12/26, 8:05 AM - Tomas: in
12/12/26, 8:06 AM - Priya: in`;
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const hr = (h) => `${h % 12 || 12}${h >= 12 ? "pm" : "am"}`;
let user, game;
const post = (u, b) => fetch(u, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(b) }).then((r) => r.json());

async function funnel() {
  const f = await (await fetch("/api/funnel")).json();
  $("funnel").innerHTML = "<table>" + f.map((r) => `<tr><td>${esc(r.step)}</td><td>${r.users}</td><td style="width:50%"><div class="bar" style="width:${r.pct}%"></div></td><td>${r.pct}%</td></tr>`).join("") + "</table>";
}
async function init() {
  $("chat").value = SAMPLE;
  user = (await post("/api/session", {})).user;
  await post("/api/track", { user, step: "onboarded" });
  funnel();
}
$("sample").onclick = () => ($("chat").value = SAMPLE);
$("imp").onclick = async () => {
  const r = await post("/api/import", { user, text: $("chat").value });
  if (r.error) { $("impOut").innerHTML = `<p>${esc(r.error)}</p>`; return; }
  $("impOut").innerHTML = `<p class="big">${r.members.length} players found${r.slot ? `, standing run ${esc(r.slot.day)} ${hr(r.slot.hour)}` : ""}${r.court ? ` at ${esc(r.court)}` : ""}</p>
  <table><tr><th>Player</th><th>Messages</th><th>In / Out</th><th>Reliability</th></tr>${r.members.map((m) => `<tr><td>${esc(m.name)}${m.phone ? " (phone found)" : ""}</td><td>${m.messages}</td><td>${m.ins} / ${m.outs}</td><td>${m.ins + m.outs ? Math.round(m.reliability * 100) + "%" : "no answers yet"}</td></tr>`).join("")}</table>
  <p class="small">${r.skipped} lines skipped (system notices, unparseable).</p>`;
  $("title").value = r.suggestedName; $("court").value = r.court || "";
  $("s2").classList.remove("hidden"); funnel();
};
$("host").onclick = async () => {
  const r = await post("/api/host", { user, title: $("title").value || undefined, court: $("court").value || undefined });
  game = r.game;
  $("hostOut").innerHTML = `<p class="big">Hosted: ${esc(game.title)}</p>`;
  $("evOut").innerHTML = `<p>Public page: <a id="evLink" href="${esc(r.link)}" target="_blank">${esc(r.link)}</a></p><p class="small">Deep link in the page: pickuprun://e/${esc(game.id)}</p>
  <h3>Notifications queued</h3><table>${r.reminders.map((m) => `<tr><td>${esc(m.when)}</td><td>${esc(m.to)}</td><td>${esc(m.text)}</td></tr>`).join("")}</table>`;
  $("s3").classList.remove("hidden"); funnel();
};
$("rs").onclick = async () => {
  for (const [n, s] of [["Dre", "in"], ["Tomas", "in"], ["Kay", "out"]]) {
    await fetch(`/e/${game.id}/rsvp`, { method: "POST", headers: { "content-type": "application/x-www-form-urlencoded" }, body: `name=${n}&status=${s}`, redirect: "manual" });
  }
  $("recap").innerHTML = `<p>RSVPs recorded. Reload the public page to see them.</p>`; funnel();
};
$("fin").onclick = async () => {
  const r = await post("/api/finish", { id: game.id, showed: ["Dre"] });
  const rc = r.game.recap;
  $("recap").innerHTML = `<h3>Recap</h3><p class="big">${esc(rc.headline)}</p><p>${esc(rc.nextRun)}</p><p class="small">No-shows: ${rc.noShows.length ? esc(rc.noShows.join(", ")) : "none"}</p>`;
};
init();
