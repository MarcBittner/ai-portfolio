import type { Edit, Plan, Thing } from "./api";

export const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const name = (t: Thing) => (t ? [t.id, t.label].filter(Boolean).join(", ") : "");
export const keyWords = (columns: string[]) => columns.join(" + ");
export const when = (iso: string) => iso.replace("T", " ").replace(/(:00)?(\+00:00|Z)$/, "").slice(0, 16);

export function headline(p: Plan): { title: string; text: string; tone: "stop" | "wait" | "go" } {
  const n = p.totals.edits;
  if (p.verdict === "nokey") {
    return { tone: "stop", title: "No key found", text: "No set of up to three columns names the same object in each build. Add a column from the source that does, such as its own record number." };
  }
  if (p.verdict === "fine") {
    const { right, gone, unplaced } = p.totals.merge;
    const rest = gone ? ` ${gone} ${gone === 1 ? "belongs to an object" : "belong to objects"} the source no longer has.` : "";
    const stay = `${right} of ${plural(n, "edit")} ${right === 1 ? "stays on its object" : "stay on their object"}.${rest}`;
    if (unplaced) {
      return { tone: "wait", title: `${plural(unplaced, "edit")} cannot be checked`, text: `No build in the file shows which object ${unplaced === 1 ? "it was" : "they were"} made on. Add the build that was live at that time. ${stay}` };
    }
    return { tone: "go", title: "The merge moves no edit to another object", text: `${stay} The key the branch has now can stay.` };
  }
  if (p.tried_key && !p.tried_key.ok) {
    return { tone: "stop", title: "This key does not hold", text: `${keyWords(p.tried_key.columns)}: ${p.tried_key.why}` };
  }
  if (p.verdict === "stop") {
    const { wrong, lost } = p.totals.merge;
    const what = [wrong && `${wrong} of ${n} edits would show on the wrong object`, lost && `${lost} of ${n} edits would vanish from the app`].filter(Boolean).join(", and ");
    const now = p.totals.today.wrong + p.totals.today.lost;
    const e = p.edits.find((x) => x.merge === "wrong" && x.today === "right") ?? p.edits.find((x) => x.merge === "wrong" || x.merge === "lost")!;
    return {
      tone: "stop", title: "Do not merge this branch",
      text: `${what}. ${now ? `${now} already ${now === 1 ? "does" : "do"} today. ` : ""}Example: ${e.edited_by} set ${e.property} to "${e.value}" on ${name(e.made_on)}. ` +
        (e.merge === "wrong" ? `After the merge it stands on ${name(e.merge_on)}.` : "After the merge nobody sees it."),
    };
  }
  if (p.verdict === "decide") {
    const none = p.totals.fates.gone + p.totals.fates.unplaced;
    return { tone: "wait", title: "The key holds. Now say who wins.", text: `${none ? `${none} of ${plural(n, "edit")} ${none === 1 ? "has" : "have"} no object to go to. The others find theirs again.` : "Each edit finds its object again."} For ${p.undecided.join(" and ")} the source keeps a value too, so choose in step 3 which side counts.` };
  }
  const f = p.totals.fates;
  return { tone: "go", title: "Ready to merge with the steps below", text: `${f.move} of ${plural(n, "edit")} can be applied again on the right object. ${n - f.move} ${n - f.move === 1 ? "stays" : "stay"} behind, each with a reason. The plan covers edits up to ${when(p.last_edit)}.` };
}

const LANDS = { lost: "nowhere, the key is gone", gone: "nowhere, the object is closed", unplaced: "unknown" };
export const landing = (e: Edit, at: "today" | "merge") => {
  const to = at === "today" ? e.today_on : e.merge_on;
  return e[at] === "right" ? "the same object" : e[at] === "wrong" ? name(to) : LANDS[e[at] as keyof typeof LANDS];
};

export const FATE: Record<Edit["fate"], string> = {
  move: "Apply again", undecided: "Waits for your choice", caught_up: "Not needed", source: "Source wins", dropped: "Dropped for no reason",
  replaced: "Replaced", gone: "Object is gone", unplaced: "Cannot be placed",
};
