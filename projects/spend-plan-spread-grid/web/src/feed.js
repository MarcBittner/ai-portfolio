/**
 * Obligated and committed money, sent by the finance system as XML.
 * @param {string} text @param {number} lines
 */
export function readCommitments(text, lines) {
  const doc = new DOMParser().parseFromString(text, "application/xml");
  const root = doc.documentElement;
  if (doc.querySelector("parsererror") || root.nodeName !== "commitments") throw new Error("The commitments feed is not readable.");
  const empty = () => Array.from({ length: lines }, () => /** @type {number[]} */ (Array(12).fill(0)));
  const obligated = empty();
  const committed = empty();
  /** @param {Element} el @param {string} name @param {number} below */
  const read = (el, name, below = 1e13) => {
    const raw = el.getAttribute(name) ?? "";
    if (!/^\d+$/.test(raw) || Number(raw) >= below) throw new Error(`The commitments feed has a wrong ${name}: "${raw}".`);
    return Number(raw);
  };
  for (const line of root.querySelectorAll("line")) {
    const id = read(line, "id", lines);
    for (const month of line.querySelectorAll("month")) {
      const m = read(month, "n", 12);
      obligated[id][m] = read(month, "obligated");
      committed[id][m] = read(month, "committed");
    }
  }
  return { obligated, committed, epoch: root.getAttribute("epoch") ?? "", revision: Number(root.getAttribute("revision")) };
}
