import { useEffect, useRef, useState } from "react";
import * as api from "./api";
import type { Desk } from "./App";
import { GapPanel, SentencePanel } from "./Panel";
import type { Guide, Result, Sentence, Status, Verdict } from "./types";
import { clock, day, firstProblem, pieces, rewriteAll, sentencesOf } from "./view";

const STATUS: Record<Status, string> = {
  current: "Still correct",
  work: "Needs work",
  ready: "Ready to approve",
  approved: "Approved",
  reopened: "Open again",
};
const TAG: Partial<Record<Verdict, string>> = {
  false: "False",
  hold: "On hold",
  check: "Check by hand",
  signed: "Checked by you",
};

type Pick = { sentence: number } | { gap: string } | null;

const startAt = (g: Guide): Pick => {
  const s = firstProblem(g);
  if (s) return { sentence: s.start };
  const gap = g.gaps.find((x) => !x.note);
  return gap ? { gap: gap.id } : null;
};

export default function Guides(desk: Desk) {
  const { work, result, busy, apply, attempt, say, guideId: id, setGuideId: setId } = desk;
  const guide = result.documents.find((d) => d.id === id) ?? result.documents[0];
  const [pick, setPick] = useState<Pick>(guide ? startAt(guide) : null);

  const proof = useRef<HTMLElement>(null);
  const [asked, setAsked] = useState(0);
  // On a narrow screen the evidence sits below the guide, out of sight.
  useEffect(() => {
    if (asked && matchMedia("(max-width: 1180px)").matches)
      proof.current?.scrollIntoView({ block: "start" });
  }, [asked]);
  const show = (next: Pick) => {
    say("");
    setPick(next);
    setAsked((n) => n + 1);
  };

  useEffect(() => {
    if (guide && guide.id !== id) {
      setId(guide.id);
      setPick(startAt(guide));
    }
  }, [guide, id, setId]);

  // A new release can break a sentence that was fine a moment ago.
  const seen = useRef(result.live);
  useEffect(() => {
    if (seen.current === result.live) return;
    seen.current = result.live;
    if (guide) setPick(startAt(guide));
  }, [guide, result.live]);

  if (!guide) return <p className="card">Add a guide under Files and settings.</p>;

  const text = work.documents.find((d) => d.id === guide.id)!;
  const chosen =
    pick && "sentence" in pick
      ? (sentencesOf(guide).find((s) => s.start === pick.sentence) ?? null)
      : null;
  const gap = pick && "gap" in pick ? (guide.gaps.find((g) => g.id === pick.gap) ?? null) : null;
  const offers = sentencesOf(guide).filter((s) => s.suggestion).length;

  const open = (g: Guide) => {
    say("");
    setId(g.id);
    setPick(startAt(g));
  };
  const after = (fresh: Result | null) => {
    const g = fresh?.documents.find((d) => d.id === guide.id);
    if (g) setPick(startAt(g));
  };
  const approve = () =>
    attempt(async () => {
      const approval = await api.approve(work, guide.id);
      await finish(approval);
    });
  const finish = async (approval: { text_hash: string; version: string }) => {
    const next = { ...work, approvals: { ...work.approvals, [guide.id]: approval } };
    await desk.commit(next);
    say(`${guide.title} is approved for release ${approval.version}.`);
  };

  return (
    <div className="desk">
      <nav className="shelf" aria-label="Guides">
        <ul>
          {result.documents.map((d) => (
            <li key={d.id}>
              <button aria-current={d.id === guide.id ? "true" : undefined} onClick={() => open(d)}>
                <span className="title">{d.title}</span>
                <span className={`status ${d.status}`}>{STATUS[d.status]}</span>
                <span className="facts">
                  {d.accuracy === null ? "Nothing to test" : `${d.accuracy} percent accurate`}
                  {d.due && `. Due ${day(d.due)}, ${clock(d.days_left)}`}
                </span>
              </button>
            </li>
          ))}
        </ul>
        <p className="key">
          Accurate means the share of testable sentences that match release {result.live}. The
          standard is {work.standard} percent. Shares are rounded down.
        </p>
        <p className="key">
          A dotted line marks a sentence that matches. Text without a line holds nothing the tool
          can test.
        </p>
      </nav>

      <article className="paper" aria-label={guide.title}>
        <div className={`gate ${guide.blockers.length ? "shut" : "clear"}`}>
          {guide.blockers.length > 0 ? (
            <>
              <h2>{guide.status === "reopened" ? `Approved for ${guide.approved_version}, open again` : "Not ready to publish"}</h2>
              <ul>
                {guide.blockers.map((b) => (
                  <li key={b.kind}>{b.text}</li>
                ))}
              </ul>
            </>
          ) : (
            <>
              <h2>
                {guide.status === "approved"
                  ? `Approved for release ${guide.approved_version}`
                  : guide.status === "current"
                    ? "No change needed"
                    : "Ready to approve"}
              </h2>
              <p>
                {guide.tally.ok + guide.tally.signed} of {guide.total} testable sentences match
                release {result.live}.
                {guide.stale.length > 0 && ` ${guide.stale.length} wrong ${guide.stale.length === 1 ? "name is" : "names are"} within the standard. Correct ${guide.stale.length === 1 ? "it" : "them"} when you can.`}
              </p>
            </>
          )}
          <div className="row">
            {offers > 1 && (
              <button
                disabled={busy}
                onClick={async () => after(await apply(rewriteAll(work, guide), `${offers} sentences reworded and tested again.`))}
              >
                Use all suggestions ({offers})
              </button>
            )}
            {guide.status !== "approved" && guide.status !== "current" && (
              <button className="primary" disabled={busy} onClick={() => void approve()}>
                Approve guide
              </button>
            )}
            {text.text !== text.original && (
              <button
                disabled={busy}
                onClick={() => void attempt(() => api.download("/api/redline", { state: work, document_id: guide.id }))}
              >
                Download tracked changes
              </button>
            )}
          </div>
        </div>

        {guide.gaps.length > 0 && (
          <div className="missing">
            <h2>Missing from this guide</h2>
            {guide.gaps.map((g) => (
              <button
                key={g.id}
                className={`gap ${g.note ? "done" : ""}`}
                aria-pressed={gap?.id === g.id}
                onClick={() => show({ gap: g.id })}
              >
                {g.title}
                <b>{g.note ? "Checked by you" : g.blocks ? "Must be settled" : "Advice"}</b>
              </button>
            ))}
          </div>
        )}

        {guide.blocks.map((b, i) => {
          const Tag = b.kind === "heading" ? (b.level === 1 ? "h2" : "h3") : "p";
          return (
            <Tag key={i} className={`line ${b.kind}`}>
              {b.kind === "step" && <span className="marker">{b.marker}</span>}
              {b.kind === "bullet" && <span className="marker">•</span>}
              <span>
                {b.sentences.map((s) => (
                  <Text key={s.start} s={s} on={chosen === s} pick={() => show({ sentence: s.start })} />
                ))}
              </span>
            </Tag>
          );
        })}
      </article>

      <aside className="proof" ref={proof} aria-label="Evidence">
        {(chosen || gap) && (
          <button
            className="back"
            onClick={() =>
              document.querySelector(".paper [aria-pressed=true]")?.scrollIntoView({ block: "center" })
            }
          >
            Back to the guide text
          </button>
        )}
        {chosen ? (
          <SentencePanel key={guide.id + chosen.start + chosen.verdict + chosen.text + result.live} {...desk} guide={guide} s={chosen} after={after} />
        ) : gap ? (
          <GapPanel key={gap.key} {...desk} guide={guide} gap={gap} after={after} />
        ) : (
          <div className="card">
            <h2>Nothing open here</h2>
            <p>Select any marked sentence to see the file and line it was tested against.</p>
          </div>
        )}
      </aside>
    </div>
  );
}

function Text({ s, on, pick }: { s: Sentence; on: boolean; pick: () => void }) {
  const body = pieces(s.text).map((p, i) => (p.bold ? <strong key={i}>{p.text}</strong> : p.text));
  if (s.verdict === "none") return <>{body} </>;
  return (
    <>
      {/* A real button cannot wrap in the middle of a line of text. */}
      <span
        role="button"
        tabIndex={0}
        className={`mark ${s.verdict}`}
        aria-pressed={on}
        onClick={pick}
        onKeyDown={(e) => {
          if (e.key !== "Enter" && e.key !== " ") return;
          e.preventDefault();
          pick();
        }}
      >
        {body}
        {TAG[s.verdict] ? <b>{TAG[s.verdict]}</b> : <span className="sr"> (matches)</span>}
      </span>{" "}
    </>
  );
}
