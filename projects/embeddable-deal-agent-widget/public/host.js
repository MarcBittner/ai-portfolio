let violations = 0;
document.addEventListener("securitypolicyviolation", () => { document.getElementById("violations").textContent = ++violations; });
for (const b of document.querySelectorAll("[data-q]")) b.addEventListener("click", () => window.DealAgent.ask(b.dataset.q));
fetch("/api/eval").then((r) => r.json()).then((rows) => {
  for (const row of rows) {
    const tr = document.getElementById("eval").insertRow();
    tr.insertCell().textContent = row.class;
    tr.insertCell().textContent = `${row.passed} / ${row.total}`;
  }
});
