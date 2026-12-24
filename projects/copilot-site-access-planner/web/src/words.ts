import { closed, people, widest, type Control, type Evaluation } from "./engine/plan";

export const CONTROL: Record<Control, { name: string; term?: string; effect: string }> = {
  grant: { name: "Give the team its own access first", effect: "The site's own group, and anyone you chose to keep, get direct access before anything is removed." },
  root: { name: "Remove wide access at site level", effect: "Takes out grants that reach past the team. Does not touch folders with their own permissions." },
  folders: { name: "Remove wide access and links on folders and files", effect: "Reaches the folders that stopped inheriting. Deletes organization and anyone links on sensitive files." },
  restrict: { name: "Limit the site to its team", term: "Restricted access control", effect: "Restricted access control: outside the group nobody opens anything, open folders included." },
  hide: { name: "Hide the site from Copilot", term: "Restricted Content Discovery", effect: "Restricted Content Discovery: Copilot skips the site for everyone, the team too. Whoever can open the files today still can." },
  label: { name: "Label the sensitive files", term: "Sensitivity label and Copilot DLP rule", effect: "A sensitivity label plus a Copilot DLP rule: Copilot does not read these files for anyone. New files are not covered." },
};

export const list = (names: string[], max = 4) =>
  names.length > max ? `${names.slice(0, max).join(", ")} and ${names.length - max} more` : names.join(", ");
export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const sameSet = (a: Control[], b: Control[]) => a.length === b.length && a.every((x) => b.includes(x));

export type Status = { tone: "bad" | "warn" | "good" | "idle"; text: string };

export function status(today: Evaluation, e: Evaluation, days: number): Status {
  const lost = people(e.cutOff).length, tail = lost ? `, locks out ${lost}` : "";
  if (closed(today) && !today.openLeaks.length && !today.liveLinks.length) return lost ? { tone: "bad", text: `Locks out ${lost}` } : { tone: "idle", text: "Nothing to fix" };
  if (!closed(e)) {
    const n = people([...e.copilotLeaks, ...e.tomorrow]).length;
    return { tone: "bad", text: `${e.copilotLeaks.length ? "Open" : "Open for new files"}: ${count(n, "person", "people")}${tail}` };
  }
  if (e.lead > days && !closed(today)) return { tone: "warn", text: `Too late: day ${e.lead}${tail}` };
  if (lost) return { tone: "bad", text: `Closed, but locks out ${lost}` };
  if (closed(today) && !e.controls.length) return { tone: "idle", text: "Does not block this wave" };
  return { tone: "good", text: `Closed on day ${e.lead}` };
}

/** Why the advised set beats the simpler routes, in the numbers of this site. */
export function why(final: Evaluation, singles: Partial<Record<Control, Evaluation>>): string[] {
  const out: string[] = [];
  const n = (f: Evaluation["cutOff"]) => people(f).length;
  if (!final.controls.length) return ["No sensitive file here reaches anyone outside its audience, so wide access can stay."];
  const { root, restrict, hide, label } = singles;
  const alone = (c: Control) => final.controls.length === 1 && final.controls[0] === c;
  if (root && root.actions.length && !alone("root")) {
    const left = n(root.copilotLeaks), cut = n(root.cutOff);
    if (left || cut) out.push(`Cleaning the site level alone ${[left ? `still lets Copilot answer ${count(widest(root.copilotLeaks).people.length, "person", "people")} from ${widest(root.copilotLeaks).path}` : "", cut ? `locks out ${list(people(root.cutOff))}` : ""].filter(Boolean).join(" and ")}.`);
  }
  if (restrict && !alone("restrict") && n(restrict.cutOff)) out.push(`Limiting the site would lock out ${list(people(restrict.cutOff))}, who own the site, work in its open folders or were kept.`);
  if (restrict && !alone("restrict") && !n(restrict.cutOff) && n(restrict.openLeaks)) out.push("Limiting the site changes little, because its team is already everyone.");
  if (hide?.actions.length && !alone("hide")) out.push(`Hiding the site takes Copilot away from ${count(n(hide.lostCopilot), "person", "people")} who should have it here, and ${count(n(hide.openLeaks), "person", "people")} can still open the files.`);
  if (label && !alone("label") && label.actions.length) out.push(label.tomorrow.length
    ? "Labeling covers the files found today. The next sensitive file saved here would be open again."
    : `Labeling leaves the files open to ${count(n(label.openLeaks), "person", "people")}.`);
  if (alone("label")) {
    out.push(`The site is meant for everyone, so removing access would lock out people who use the rest of it.`);
    out.push(`${count(n(final.openLeaks), "person", "people")} can still open the file by hand. Ask the owner to move it to a site of its own.`);
  }
  if (alone("restrict")) out.push("Nobody outside the team works here, so one setting does it. The wide grants stay underneath: if the limit is ever lifted, they are live again.");
  return out;
}
