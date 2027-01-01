document.getElementById("print").addEventListener("click", () => window.print());
for (const table of document.querySelectorAll("table")) {
  const [head, ...rows] = table.rows;
  for (const row of rows) [...row.cells].forEach((cell, i) => { cell.dataset.label = head.cells[i].textContent; });
}
