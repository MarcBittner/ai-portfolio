import { useState } from "react";
import { readTicket } from "./api";
import type { Gap, Outcome, Reading, Report, Sources, Version } from "./types";
import { answer, gapNumber, lineAt, MISTAKE } from "./view";

export function GapCard({ report, version, sources, onPin, onNext }: {
  report: Report; version: Version; sources: Sources; onPin: (gap: Gap, expected: Outcome) => void; onNext: () => void;
}) {
  const missed = report.versions.filter((v) => v.result === "missed").length;
  const gap = version.gap;
  return (
    <section id="gap" className={`card gap ${version.result}`}>
      <div className="bar">
        <h3>{version.result === "missed" ? `Gap ${gapNumber(report, version.id)} of ${missed}` : version.result === "noticed" ? "Noticed" : "Not tried"}, line {version.line}</h3>
        {missed > (version.result === "missed" ? 1 : 0) && <button onClick={onNext}>Next gap</button>}
      </div>
      <p>What if {MISTAKE[version.kind]}?</p>
      <div className="scroll diff">
        <pre className="now">{lineAt(sources.after, version.line)}</pre>
        <pre className="other">{version.lineAfter}</pre>
      </div>
      {version.result === "noticed" && <p>With the second line, <code>{version.noticedBy}</code> goes red. The tests catch this mistake.</p>}
      {version.result === "unchecked" && <p>The time ran out before this version was tried.</p>}
      {version.result === "missed" && !gap && (
        <p>All tests stay green with the second line. {version.tried} calls were tried and both versions gave the same answer each time, or
          the search could not build a call. They may mean the same. Look at this line yourself.</p>
      )}
      {gap && <Decision gap={gap} version={version} sources={sources} onPin={onPin} />}
    </section>
  );
}

function Decision({ gap, version, sources, onPin }: {
  gap: Gap; version: Version; sources: Sources; onPin: (gap: Gap, expected: Outcome) => void;
}) {
  const [reading, setReading] = useState<Reading | null>(null);
  const [problem, setProblem] = useState("");
  const [asking, setAsking] = useState(false);
  const [own, setOwn] = useState("");

  async function read() {
    setAsking(true);
    setProblem("");
    try {
      setReading(await readTicket(sources, version, gap));
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setAsking(false);
    }
  }

  return (
    <>
      <p>All tests stay green with the second line. This call shows the difference:</p>
      <p className="call"><code>{gap.call}</code></p>
      {gap.params.length > 0 && (
        <dl className="params">{gap.params.map((p) => <div key={p.name}><dt>{p.name}</dt><dd>{p.value}</dd></div>)}</dl>
      )}
      <div className="answers">
        <div className="now"><small>the code now</small><b>{answer(gap.code)}</b></div>
        <div className="other"><small>the other version</small><b>{answer(gap.other)}</b></div>
      </div>

      {sources.ticket.trim() && !reading && <button disabled={asking} onClick={() => void read()}>{asking ? "Reading the ticket" : "What does the ticket say?"}</button>}
      {problem && <p className="error" role="alert">{problem}</p>}
      {reading && (
        <div className="reading">
          <small>{reading.source === "model" ? "Read by a language model" : "Found by matching words, no model used"}</small>
          {reading.lines.map((l) => <blockquote key={l}>{l}</blockquote>)}
          <p>{reading.side === "code" && <b>Suggests the code is right. </b>}
            {reading.side === "other" && <b>Suggests the other version is right. </b>}{reading.why}</p>
          <small>{reading.note}</small>
        </div>
      )}

      <h4>Which answer is right?</h4>
      <div className="choices">
        <button className="main" onClick={() => onPin(gap, gap.code)}>The code is right, add this test</button>
        <button className="main warn" onClick={() => onPin(gap, gap.other)}>The other version is right, add this test</button>
        {gap.code.java !== "" && (
          <form onSubmit={(e) => { e.preventDefault(); onPin(gap, { kind: "returns", java: own.trim() }); }}>
            <label>Neither, it must return <input value={own} maxLength={200} placeholder={gap.code.kind === "returns" ? gap.code.java : gap.other.java}
              onChange={(e) => setOwn(e.target.value)} /></label>
            <button disabled={!own.trim()}>Add this test</button>
          </form>
        )}
      </div>
    </>
  );
}

export function RedCard({ version, test, expected, matchesOther, onFix, onEdit }: {
  version: Version; test: string; expected: Outcome; matchesOther: boolean; onFix: () => void; onEdit: () => void;
}) {
  return (
    <section className="card gap missed">
      <h3>You found a mistake in the code</h3>
      <p>The new test says <code>{test}</code> {answer(expected)}. The code answers something else, so the test is red, as it should be.</p>
      {matchesOther && (
        <>
          <p>The other version of line {version.line} gives the answer you chose:</p>
          <div className="scroll diff"><pre className="right">{version.lineAfter}</pre></div>
        </>
      )}
      <div className="choices">
        {matchesOther && <button className="main" onClick={onFix}>Use it on line {version.line}</button>}
        <button onClick={onEdit}>Edit the code myself</button>
      </div>
    </section>
  );
}
