import type { Action, BadgeText, Person, Plan } from "./engine/types";

export function BadgeCard({ b, old, no }: { b: BadgeText; old?: boolean; no?: string }) {
  return (
    <div className={`badge${old ? " old" : ""}`} data-type={b.type.toLowerCase()}>
      <span className="type">{b.type || "Attendee"}{no && <em>No. {no.replace("row ", "")}</em>}</span>
      <strong>{b.name}</strong>
      <span>{b.title || "\u00a0"}</span>
      <span>{b.company || "\u00a0"}</span>
    </div>
  );
}

const EMPTY: Record<string, string> = {
  new: "Nobody needs a first badge.",
  reprint: "No printed badge has to be replaced.",
  pull: "No badge has to come off the table.",
  leave: "No printed badge is right as it is.",
};

export function Pile({ plan, action }: { plan: Plan; action: Exclude<Action, "ask" | "none"> }) {
  const people = plan.people
    .filter((p) => (action === "pull" ? p.action !== "ask" && p.action !== "reprint" && p.pull.length : p.action === action))
    .sort((a, b) => a.name.localeCompare(b.name));
  if (!people.length) return <p className="empty">{EMPTY[action]}</p>;
  if (action === "leave") return <LeaveTable people={people} />;
  return (
    <ul className="pile">
      {people.map((p) => (
        <li key={p.key}>
          <div className="cards">
            {action === "pull" && p.pull.map((b) => <BadgeCard key={b.row} b={b} old no={b.no} />)}
            {action === "reprint" && <><BadgeCard b={p.pull[0]} old no={p.pull[0].no} /><span className="to" aria-label="becomes">→</span></>}
            {action !== "pull" && <BadgeCard b={p.next!} />}
          </div>
          <Reasons p={p} />
        </li>
      ))}
    </ul>
  );
}

function Reasons({ p }: { p: Person }) {
  return (
    <ul className="reasons">
      {p.reasons.map((r) => <li key={r}>{r}</li>)}
      {p.regRows.length === 1 && <li className="src">Registration export, row {p.regRows[0]}</li>}
    </ul>
  );
}

function LeaveTable({ people }: { people: Person[] }) {
  const noted = [...people].sort((a, b) => Number(b.reasons.length > 0) - Number(a.reasons.length > 0));
  return (
    <div className="scroll">
      <table className="leave">
        <thead><tr><th>No.</th><th>Badge</th><th>Company</th><th>Type</th><th>Note</th></tr></thead>
        <tbody>
          {noted.map((p) => (
            <tr key={p.key}><td>{p.keep!.no}</td><td>{p.keep!.name}</td><td>{p.keep!.company}</td><td>{p.keep!.type}</td><td>{p.reasons.join(". ")}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
