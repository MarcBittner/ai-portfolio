import { Copy } from "./Copy.tsx";
import { bits } from "./engine.ts";
import type { Plan, Survey, Workspace } from "./types.ts";
import { count, list, mergeList, reading, refOf } from "./words.ts";

export function MergeList({ ws, s, plan }: { ws: Workspace; s: Survey; plan: Plan }) {
  const order = plan.order ?? bits(plan.mask), read = reading(ws, plan), total = s.runs.get(plan.mask)!.total;
  const newer = order.map((i) => ws.branches[i]).filter((b) => b.version > 1);
  return (
    <section className="merge">
      <div>
        <h2>Today's merge list</h2>
        <p>{plan.order ? "Main stays green after each merge in this order." : "Merge these in one go: between the single merges a check is red."} All {total} checks are green on the merged code.</p>
        <ol>{order.map((i) => <li key={ws.branches[i].id}><b>{ws.branches[i].name}</b> <code>{refOf(ws.branches[i])}</code></li>)}</ol>
        {newer.length > 0 && <p className="first">Before the merge, commit the accepted answer to {list(newer.map(refOf))}. The copied list holds the files.</p>}
        <Copy text={mergeList(ws, s, plan)} label="Copy merge list" />
      </div>
      <div>
        <h2>A person still reads</h2>
        {read.length ? (
          <div className="scroll"><table><thead><tr><th>Because it touches</th><th>Files</th><th>Changed lines</th></tr></thead>
            <tbody>{read.map((r) => <tr key={r.why}><td>{r.why}</td><td>{r.files.map((f) => <code key={f}>{f} </code>)}</td><td>{r.lines}</td></tr>)}</tbody></table></div>
        ) : <p>No file in this list is marked for reading.</p>}
        <p className="small">Green checks only show what somebody wrote a check for. {count(read.reduce((n, r) => n + r.lines, 0), "line")} to read before the merge.</p>
      </div>
    </section>
  );
}
