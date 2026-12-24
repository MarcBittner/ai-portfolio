import { Fragment, useState } from "react";
import type { Change, Report, Ticket, Trace } from "./types";
import { advice, clock, count, headline, portNumber, silent } from "./view";

export function Tag({ letter }: { letter: string | null }) {
  return letter ? <span className={`tag t${letter}`}>{letter}</span> : null;
}

export function Steps({ trace }: { trace: Trace }) {
  return (
    <ol className="steps">
      {trace.steps.map((s, i) => (
        <li key={i} className={s.ok ? "" : "stop"}>
          <b>{s.stage}</b><span>{s.text}</span><i>{s.ok ? "ok" : "stops here"}</i>
        </li>
      ))}
    </ol>
  );
}

function Copy({ text, label }: { text: string; label: string }) {
  const [state, setState] = useState(label);
  return (
    <button onClick={() => navigator.clipboard?.writeText(text).then(() => setState("Copied"), () => setState("Copy it by hand"))
      ?? setState("Copy it by hand")}>{state}</button>
  );
}

const STATES = { fault: "", clean: "Desk job", fixed: "Answer it", unchecked: "No check", unknown: "Not in inventory" };

function More({ t }: { t: Ticket }) {
  if (t.state === "fixed") {
    return <><p>{t.reply}</p><Copy text={t.reply} label="Copy reply" /></>;
  }
  if (t.state === "clean" && t.trace) {
    return <><p>Every network check for {t.asset} passes, so start at the desk and not in the switches.</p><Steps trace={t.trace} /></>;
  }
  if (t.state === "unchecked" && t.trace) {
    return <><p>{t.asset} is on the network, but no line in the list of checks covers it. The app cannot say more about it.</p>
      <Steps trace={t.trace} /></>;
  }
  return <p>{t.asset ? `${t.asset} is not in the inventory` : "The ticket names no asset"}, so its path cannot be followed.
    Add it in Files.</p>;
}

function Tickets({ tickets }: { tickets: Ticket[] }) {
  const [open, setOpen] = useState("");
  return (
    <ul className="tickets">
      {tickets.map((t) => {
        const body = (
          <>
            <time>{clock(t.opened)}</time>
            <span className="mark">{t.state === "fault" ? <Tag letter={t.letter} /> : <em className={t.state}>{STATES[t.state]}</em>}</span>
            <span className="words">{t.text}<small>{[t.asset, t.user, t.id].filter(Boolean).join(" · ")}</small></span>
          </>
        );
        return (
          <Fragment key={t.id + t.asset}>
            <li>{t.state === "fault"
              ? <a href={`#/fault/${t.letter}/${encodeURIComponent(t.id)}`}>{body}</a>
              : <button aria-expanded={open === t.id} onClick={() => setOpen(open === t.id ? "" : t.id)}>{body}</button>}</li>
            {open === t.id && t.state !== "fault" && <li className="more"><More t={t} /></li>}
          </Fragment>
        );
      })}
    </ul>
  );
}

function Faceplates({ report }: { report: Report }) {
  return (
    <div className="rack">
      {report.switches.map((s) => (
        <div className="plate" key={s.name}>
          <span className="name">{s.name}</span>
          <div className="ports" style={{ gridTemplateColumns: `repeat(${Math.ceil(s.ports.length / 2)}, minmax(0, 1fr))` }}>
            {s.ports.map((p) => {
              const says = `${s.name} ${p.name}: ${p.assets.join(", ") || (p.uplink ? "uplink" : "nothing known")}, ${p.status}, `
                + (p.vlan === "trunk" ? "trunk" : `VLAN ${p.vlan}`);
              return p.letter
                ? <a key={p.name} className={`port t${p.letter}`} href={`#/fault/${p.letter}`} title={says} aria-label={says}>
                    {p.letter}</a>
                : <span key={p.name} className={`port ${p.up ? "up" : ""}`} title={says}>{p.up ? portNumber(p.name) : ""}</span>;
            })}
          </div>
        </div>
      ))}
      <p className="legend"><span className="port up" /> works <span className="port" /> nothing plugged in
        <span className="port tA">A</span> stopped by that fault</p>
    </div>
  );
}

export function Morning({ report, changes, notice, onUndo }: {
  report: Report; changes: Change[]; notice: string; onUndo: () => void;
}) {
  const first = report.faults[0];
  const open = report.policy.filter((p) => p.open.length);
  return (
    <>
      {notice && <p className="notice" role="status">{notice}</p>}
      <section className="lead">
        <p className="what">For the person who answers the helpdesk and runs the switches. This page reads the tickets next to the
          switch logs and the DHCP export, finds the faults they share, and tries each fix on a copy before you type it.</p>
        <h1>{headline(report).split(/(?<=\.) /).map((s) => <span key={s}>{s} </span>)}</h1>
        {first && <div className="start">
          <Tag letter={first.letter} />
          <p><b>Start here: {first.title}.</b> {advice(first)}</p>
          <a className="button" href={`#/fault/${first.letter}`}>Open fault {first.letter}</a>
        </div>}
      </section>
      <div className="columns">
        <section>
          <h2>Tickets as they came in</h2>
          <Tickets tickets={report.tickets} />
        </section>
        <div className="side">
          <section>
            <h2>Faults, in the order to fix them</h2>
            {!report.faults.length && <p>No device in the inventory fails a check.</p>}
            {report.faults.length > 0 && <ol className="faults">
              {report.faults.map((f) => (
                <li key={f.letter}><a href={`#/fault/${f.letter}`}>
                  <Tag letter={f.letter} />
                  <span className="words">{f.title}<small>{count(f.tickets.length, "ticket")}
                    {silent(f) ? `, ${count(silent(f), "more device")} not reported` : ""}</small></span>
                  <em className={f.visit ? "walk" : ""}>{f.visit ? "Go there" : f.fix ? "From your desk" : "Needs a decision"}</em>
                </a></li>
              ))}
            </ol>}
          </section>
          {changes.length > 0 && <section>
            <h2>Applied to this copy</h2>
            <ol className="applied">{changes.map((c, i) => <li key={i}><b>{c.target === "DHCP" ? "DHCP server" : c.target}</b><pre>{c.text}</pre></li>)}</ol>
            <button onClick={onUndo}>Undo last change</button>
          </section>}
          <section>
            <h2>Where it breaks</h2>
            <Faceplates report={report} />
          </section>
        </div>
      </div>
      <section className="notes">
        <div>
          <h2>Inventory to correct</h2>
          {!report.drift.length && !report.unlisted.length && <p>The inventory matches what the switches see.</p>}
          <ul>
            {report.drift.map((d) => <li key={d.asset}><b>{d.asset}</b> is recorded on {d.recorded}, the switch sees it on {d.seen}.</li>)}
            {report.unlisted.map((u) => <li key={u.mac}><b>{u.mac}</b> is not in the inventory. It is on {u.switch} {u.port}, VLAN {u.vlan}.</li>)}
          </ul>
        </div>
        <div>
          <h2>Paths that must stay closed</h2>
          {!report.policy.length && <p>The list of checks has no “deny” line.</p>}
          {report.policy.length > 0 && !open.length && <p>All {report.policy.length} are closed. Every rehearsal checks them again.</p>}
          <ul>{report.policy.map((p) => <li key={p.check}>{p.check}: {p.open.length
            ? <b className="bad">open for {p.open.join(", ")}</b> : "closed"}</li>)}</ul>
        </div>
        {report.gaps.length > 0 && <div>
          <h2>Not part of the answer</h2>
          <ul>{report.gaps.map((g) => <li key={g}>{g}</li>)}</ul>
        </div>}
      </section>
    </>
  );
}
