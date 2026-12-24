import type { Rehearsal } from "./core/bridge.ts";
import { correctFeed } from "./core/feed.ts";
import { type Judgement, otherBlocks } from "./core/judge.ts";
import type { Build, InstalledGroup, OutcomeKind, Platform } from "./core/types.ts";
import { save } from "./files.ts";

const NAMES = { win: "Windows", mac: "macOS" } as const;
const KIND: Record<OutcomeKind, { label: string; tone: string }> = {
  updates: { label: "Updates", tone: "go" },
  emulated: { label: "Updates, emulated", tone: "go" },
  current: { label: "Nothing to do", tone: "kept" },
  held: { label: "Left alone", tone: "kept" },
  refuses: { label: "Refuses it", tone: "stop" },
  locked: { label: "Locked out", tone: "locked" },
  breaks: { label: "Breaks", tone: "locked" },
};
const chip = (g: InstalledGroup) => (g.platform === "mac" ? (g.arch === "arm64" ? "Apple silicon" : "Intel") : g.arch);

/** Two full hashes push the end of the line out of sight; the first characters are enough to compare. */
const shortHashes = (log: string) => log.replace(/[A-Za-z0-9+/]{64,}=*/g, (hash) => `${hash.slice(0, 16)}…`);

interface Props {
  platform: Platform;
  build: Build | null;
  asRead: Build | null;
  judged: Judgement | null;
  total: InstalledGroup[];
  rehearsal: Rehearsal | null;
  /** Copies the plan leaves behind on purpose. */
  loss: number;
  wayOut: boolean;
  bridgeVersion: string | null;
  onFeed: (text: string) => void;
}

export function Lane({ platform, build, asRead, judged, total, rehearsal, loss, wayOut, bridgeVersion, onFeed }: Props) {
  if (!build || !judged) {
    const users = total.filter((g) => g.platform === platform).reduce((n, g) => n + g.users, 0);
    return (
      <section className="lane" aria-label={NAMES[platform]}>
        <h2>{NAMES[platform]}</h2>
        <p>No {NAMES[platform]} build in this folder. {users} installed copies stay on what they have.</p>
      </section>
    );
  }
  const rows = rehearsal
    ? rehearsal.groups.map((g) => ({ group: g.group, outcome: g.second ?? g.first, arrive: g.arrive, moved: g.second !== null }))
    : judged.groups.map((g) => ({
      group: g.group, outcome: g.outcome, moved: false, arrive: KIND[g.outcome.kind].tone === "go" ? g.outcome.offered : 0,
    }));
  const go = rehearsal ? rehearsal.go && !otherBlocks(judged).length : judged.go;
  const arrive = rehearsal ? rehearsal.arrive : judged.arrive;
  const fix = correctFeed(build);
  const cause = go ? undefined : judged.checks.find((c) => c.status === "block" && !(rehearsal && c.id === "owner"));
  const lockedOut = wayOut && cause?.id === "owner";
  const changed = asRead !== null && asRead.feedText !== build.feedText;

  return (
    <section className="lane" aria-label={NAMES[platform]}>
      <div className="lane-head">
        <h2>{NAMES[platform]} {build.feed?.version}</h2>
        <span className={`stamp ${go ? "go" : loss ? "locked" : "stop"}`}>{loss ? `Go without ${loss}` : go ? (rehearsal ? `Go, through ${bridgeVersion}` : "Go") : "Hold"}</span>
      </div>
      <p className="reach" aria-live="polite">
        <b>{arrive}</b> of {judged.total} installed copies {rehearsal ? `reach ${judged.version} in two steps` : "would update"}
      </p>
      <div className="meter" aria-hidden="true">
        {rows.filter((r) => r.group.users > 0).map((r, i) => (
          <span key={i} className={rehearsal?.problem ? "stop" : KIND[r.outcome.kind].tone} style={{ flexGrow: r.group.users }} />
        ))}
      </div>
      {rehearsal?.problem && <p className="error">{rehearsal.problem}</p>}
      {cause && <div className="cause"><b>{cause.line}</b><p>{cause.detail}</p></div>}
      {(fix.changes.length > 0 || changed || lockedOut) && <div className="row">
        {fix.changes.length > 0 && <button type="button" className="main" onClick={() => onFeed(fix.text)}>Write corrected {build.feedName}</button>}
        {lockedOut && <a className="button" href="#way-out">See the way out</a>}
        {changed && <button type="button" onClick={() => save(build.feedName, build.feedText ?? "")}>Save {build.feedName}</button>}
        {changed && <button type="button" onClick={() => onFeed(asRead.feedText ?? "")}>Undo</button>}
      </div>}
      {fix.changes.length > 0 && <p className="changes">The button changes this:</p>}
      {fix.changes.length > 0 && <ul className="changes list">{fix.changes.map((c) => <li key={c}>{c}</li>)}</ul>}
      <ul className="copies">
        {rows.map((r, i) => (
          <li key={i}>
            <b className="count">{r.group.users}</b>
            <div>
              <div className="who">
                on {r.group.version}, {chip(r.group)}, {NAMES[platform]} {r.group.os}
                <span className={`tag ${KIND[r.outcome.kind].tone}`}>{KIND[r.outcome.kind].label}</span>
              </div>
              <div className="why">
                {r.moved && (KIND[r.outcome.kind].tone === "go" ? `${r.group.version} → ${bridgeVersion} → ${judged.version}. ` : `Reaches ${bridgeVersion}, then stops. `)}{r.outcome.why}
                {r.outcome.offered < r.group.users && ` Offered to ${r.outcome.offered} for now.`}
                {r.moved && KIND[r.outcome.kind].tone === "go" && r.arrive < r.outcome.offered && ` ${r.outcome.offered - r.arrive} not opened during the wait are lost.`}
              </div>
              {r.outcome.log && <code className="log">{shortHashes(r.outcome.log)}</code>}
            </div>
          </li>
        ))}
      </ul>
      <h3>What the files say</h3>
      <ul className="checks">
        {judged.checks.map((c) => {
          const solved = c.id === "owner" && rehearsal?.go;
          const status = solved ? "ok" : c.status;
          return (
            <li key={c.id} className={status}>
              <span className="mark">{status === "ok" ? "OK" : status === "warn" ? "Warn" : "Stop"}</span>
              <div>
                <b>{c.title}</b>
                <div>{solved ? `Accepted once a copy is on ${bridgeVersion}` : c.line}</div>
                {status !== "ok" && c !== cause && c.detail && <p>{c.detail}</p>}
              </div>
            </li>
          );
        })}
      </ul>
      {build.feedText !== null && (
        <details>
          <summary>Edit {build.feedName}</summary>
          <textarea aria-label={`Text of ${build.feedName}`} rows={11} spellCheck={false} wrap="off" value={build.feedText} onChange={(e) => onFeed(e.target.value)} />
        </details>
      )}
    </section>
  );
}
