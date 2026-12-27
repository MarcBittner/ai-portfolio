import { useState } from "react";
import { Copy } from "./Copy.tsx";
import type { Answer, Key, Role } from "./types.ts";
import { closing, early, folded, plural, ROLE, runbook, sayTime, waits } from "./words.ts";

export type Way = "now" | "bridge";
const spaced = (hosts: string[]) => folded(hosts).split(",").map((h, i) => <span key={h}>{i > 0 && ", "}<span className="one">{h}</span></span>);
const ROLES: Role[] = ["compute", "login", "controller"];

export function Rules({ a, names, way }: { a: Answer; names: Record<Key, string>; way: Way | null }) {
  const [role, setRole] = useState<Role>("compute");
  const bridged = way === "bridge" && a.bridge.some((b) => b.to === role);
  const text = (bridged ? a.bridged : a.files)[role];
  return (
    <section id="rules">
      <h2>{a.held.stopped + a.held.doors === 0 ? `Rules that fit: all ${a.held.needs} needs get through, no other TCP or UDP does` : "The written rules still do not fit"}</h2>
      {a.added.length > 0 ? <>
        <p>First give each program a fixed range of ports. They lie above the ones Linux hands out by itself.</p>
        <div className="set">{a.added.map((x) => <figure className="file" key={x.file}><figcaption>add to {x.file}</figcaption><pre tabIndex={0}>{x.lines.join("\n")}</pre></figure>)}</div>
      </> : <p>Your port ranges are already fixed. Only the rules change.</p>}
      <div className="tabs" role="group" aria-label="Rules for">
        {ROLES.map((r) => <button key={r} aria-pressed={r === role} onClick={() => setRole(r)}>{names[r]}</button>)}
      </div>
      <p>{bridged ? `For the ${ROLE[role]} that wait for a job. The lines under "Bridge" go once that job has ended.` : `For the ${ROLE[role]}, ${a.hosts[role]} in all.`}</p>
      <figure className="file tall"><figcaption>{names[role]}{bridged ? ", with the bridge" : ""}</figcaption><pre tabIndex={0}>{text}</pre></figure>
      <div><Copy text={text} label="Copy these rules" /></div>
    </section>
  );
}

export function Rollout({ a, way, choose }: { a: Answer; way: Way | null; choose: (w: Way) => void }) {
  const { hit, hosts, jobs } = a.rollout;
  const held = hosts.filter(waits);
  return (
    <section id="switch">
      <h2>When may each host switch?</h2>
      <p className="text">{jobs === 0 ? "No job is running, so each host can switch now." :
        "A running srun or MPI rank keeps the port it took when it started. The new ranges only help jobs that start later."}</p>
      {jobs > 0 && <div className="tabs" role="group" aria-label="How to switch">
        <button aria-pressed={way === "now"} onClick={() => choose("now")}>Switch every host now</button>
        <button aria-pressed={way === "bridge"} onClick={() => choose("bridge")}>Switch with a bridge</button>
      </div>}
      {jobs > 0 && early(a) && <p className="note">Your files already set a port range. A job that started before you set it still uses an old port, and squeue does not show that. If such a job runs, check with slurm.conf and openmpi-mca-params.conf as they were before.</p>}
      {jobs > 0 && way === "now" && (hit.length ? <>
        <p className="verdict bad">{hit.length} of {plural(jobs, "running job")} can hang.</p>
        <div className="scroll"><table>
          <thead><tr><th>Job</th><th>What can be cut</th><th>On</th><th>Time limit ends</th></tr></thead>
          <tbody>{hit.map((j) => <tr key={j.id}><td>{j.id}<small>{j.name}</small></td>
            <td>{[j.srun && "output and end messages of srun", j.mpi && "new MPI connections between nodes"].filter(Boolean).join("; ")}</td>
            <td>{spaced(j.hosts)}</td><td>{j.ends ? sayTime(j.ends) : "none"}</td></tr>)}</tbody>
        </table></div>
        <p className="lab">Tried on a real four-host Slurm cluster on 27 December 2026: after such a switch srun printed nothing more, and it was still waiting 22 seconds later, with 4 seconds of work left. An MPI job that sent its first message after the switch waited too. With the bridge both ended normally. MPI connections that were already open went on.</p>
      </> : <p className="verdict good">No running job is cut. Each host can switch now.</p>)}
      {jobs > 0 && way === "bridge" && <>
        <p className="verdict good">No job hangs. {closing(hosts)}</p>
        <p className="text">{held.length ? "The bridge keeps the old ports open between the cluster's own hosts only. Everybody else is shut out from the first minute. Times are the time limits from squeue, on the cluster's clock." : "Load the final rules on each host."}</p>
        <div className="scroll"><table>
          <thead><tr><th>Hosts</th><th>Load now</th><th>Load the final rules</th></tr></thead>
          <tbody>{hosts.map((g, k) => <tr key={k}><td>{spaced(g.hosts)}</td><td>{waits(g) ? "rules with the bridge" : "final rules"}</td>
            <td>{!waits(g) ? "loaded already" : g.at ? <>{sayTime(g.at)}<small>when job {g.job}, {g.name}, reaches its limit</small></> : <>no time known<small>job {g.job}, {g.name}, has no limit</small></>}</td></tr>)}</tbody>
        </table></div>
        <div><Copy main text={runbook(a)} label="Copy the order of work" /></div>
      </>}
    </section>
  );
}
