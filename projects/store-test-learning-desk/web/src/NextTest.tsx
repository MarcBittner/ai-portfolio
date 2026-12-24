import { useEffect, useRef, useState } from "react";
import { post, Refused } from "./api";
import { NoteBox } from "./NoteBox";
import { NumberField } from "./NumberField";
import type { Counts, Desk, Evidence, Learned, PlayEdit, Row, StoreEdit } from "./types";
import { leftOut, money, pct, place, preset, type Preset, REASON, points, span, STATE, state, whole } from "./view";

type Props = {
  desk: Desk; request: object; learned: { result: Learned } | null; stale: boolean;
  onStore: (name: string) => void; onEdit: (e: StoreEdit) => void; onPlay: (play: string, e: PlayEdit) => void;
  onRecorded: (csv: string, l: Learned) => void; onUndo: () => void; onRelease: () => void;
};

export function NextTest({ desk, request, learned, stale, onStore, onEdit, onPlay, onRecorded, onUndo, onRelease }: Props) {
  const { store, rows, library_pick: lib } = desk;
  const first = rows.find((r) => r.status === "test");
  const [chosen, setChosen] = useState<string | null>(learned?.result.play ?? null);
  const row = rows.find((r) => r.play === chosen) ?? first ?? rows[0];
  const detail = useRef<HTMLElement>(null);
  const justRecorded = useRef(false);
  const [lo, hi] = span(rows.flatMap((r) => [r.low, r.high]));
  const open = (play: string) => {
    setChosen(play);
    requestAnimationFrame(() => detail.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  };

  return (
    <>
      <section className="store" aria-label="Store">
        <label className="field">
          <span>Store</span>
          <select value={store.name} onChange={(e) => { setChosen(null); onStore(e.target.value); }}>
            {desk.stores.map((s) => <option key={s.name} value={s.name}>{s.name}{s.shared ? "" : " (private)"}</option>)}
          </select>
        </label>
      </section>

      <section className="versus" aria-label="Two answers">
        <article className="old">
          <h2>Averaging past winners says</h2>
          {lib ? (
            <>
              <h3>{lib.play}</h3>
              <p className="big"><s>{pct(lib.library_uplift)}</s> <small>orders per visitor</small></p>
              <p>The average of {lib.library_wins} winning test{lib.library_wins === 1 ? "" : "s"}. Counting the tests that lost and
                dropping bad evidence, expect <b>{pct(lib.uplift)}</b>.</p>
              <button onClick={() => open(lib.play)}>See what is wrong with it</button>
            </>
          ) : <p>No change that is still untested here has a winning test.</p>}
        </article>
        <article className="new">
          <h2>This desk says</h2>
          {first ? (
            <>
              <h3>{first.play}</h3>
              <p className="big">{pct(first.uplift)} <small>80% range {pct(first.low)} to {pct(first.high)}</small></p>
              <p>Worth about <b>{money(first.net)}</b> of margin in 180 days, after {first.build_days} days of building it.</p>
              <button className="main" onClick={() => open(first.play)}>See the evidence</button>
            </>
          ) : <p>Every change in the ledger has a clean test at this store.</p>}
        </article>
      </section>

      <section>
        <h2>All changes for {store.name}</h2>
        <div className="fields">
        <NumberField label="Visitors a month" value={store.monthly_visitors} min={1000} max={500000000} onSave={(n) => onEdit({ monthly_visitors: Math.round(n) })} />
        <NumberField label="Visitors who order" unit="%" value={+(store.conversion * 100).toFixed(2)} min={0.1} max={50} onSave={(n) => onEdit({ conversion: n / 100 })} />
        <NumberField label="Average order" prefix="$" value={store.order_value} min={1} max={100000} onSave={(n) => onEdit({ order_value: n })} />
        <NumberField label="Margin" unit="%" value={+(store.margin * 100).toFixed(1)} min={1} max={100} onSave={(n) => onEdit({ margin: n / 100 })} />
        {store.assumed && <p className="muted wide">Visitors, average order and margin are starting guesses for a store read from your ledger. Type the real ones.</p>}
        </div>
        <div className="scroll">
          <table className="ranking stack">
            <thead><tr><th>Change</th><th className="n">Expect here</th><th>80% range</th>
              <th className="n">Winners' average</th><th className="n">Worth, 180 days</th><th>State</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.play} className={r.play === row.play ? "on" : ""}>
                  <td><button className="link" aria-pressed={r.play === row.play} onClick={() => open(r.play)}>{r.play}</button></td>
                  <td className="n" data-label="Expect here"><b>{pct(r.uplift)}</b></td>
                  <td data-label="80% range"><Bar row={r} lo={lo} hi={hi} /></td>
                  <td className="n muted" data-label="Winners' average">{r.library_wins ? pct(r.library_uplift) : "no winner"}</td>
                  <td className="n" data-label="Worth, 180 days">{money(r.net)}</td>
                  <td data-label="State"><span className={`tag ${state(r, first)}`}>{STATE[state(r, first)]}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted">Worth = extra margin if a 4-week test runs and the change stays only when it looks better, less building at
          $700 a day. The dark line on each bar is 0%.
          A tested change is kept from a 90% chance that it helps, and dropped under 50%.</p>
      </section>

      <section ref={detail} className="detail" aria-label="Chosen change">
        <h2>{row.play} at {store.name}</h2>
        <Why row={row} store={store.name} />
        <div className="fields">
          <NumberField label="Visitors who see it" unit="%" value={+(row.exposure * 100).toFixed(1)} min={1} max={100} onSave={(n) => onPlay(row.play, { exposure: n / 100 })} />
          <NumberField label="Days to build" value={row.build_days} min={0} max={365} onSave={(n) => onPlay(row.play, { build_days: n })} />
          <p className="muted">A 4-week test here can reliably show a change of {(row.smallest_visible * 100).toFixed(1)}% or more, up or down.
            {row.smallest_visible > Math.abs(row.uplift) && row.status === "test"
              ? " That is more than we expect, so one test may stay unclear. The estimate then leans on the other stores." : ""}</p>
        </div>
        <EvidenceTables row={row} />
        <RecordForm key={`${row.play}|${store.name}|${row.exposure}|${store.monthly_visitors}|${store.conversion}`}
          row={row} desk={desk} request={request} recorded={learned?.result.play === row.play} onRecorded={(csv, l) => { justRecorded.current = true; setChosen(row.play); onRecorded(csv, l); }} />
        {learned && learned.result.play === row.play && <LearnedBox l={learned.result} stale={stale} show={justRecorded.current} onUndo={onUndo} onRelease={onRelease} />}
        <NoteBox play={row.play} other={desk.stores.find((s) => s.name !== store.name)?.name ?? "another store"} request={request} />
      </section>
    </>
  );
}

function Bar({ row, lo, hi }: { row: Row; lo: number; hi: number }) {
  const a = place(row.low, lo, hi), b = place(row.high, lo, hi);
  return (
    <span className="bar" role="img" aria-label={`${pct(row.low)} to ${pct(row.high)}`}>
      <i className="zero" style={{ left: `${place(0, lo, hi)}%` }} />
      <i className="range" style={{ left: `${a}%`, width: `${b - a}%` }} />
      <i className="mid" style={{ left: `${place(row.uplift, lo, hi)}%` }} />
    </span>
  );
}

function Why({ row, store }: { row: Row; store: string }) {
  const out = leftOut(row.evidence), used = row.evidence.length - out.length;
  const cases = out.filter((e) => e.reason === "case_study").length;
  return (
    <p className="lead">
      Expect <b>{pct(row.uplift)}</b>, somewhere from {pct(row.low)} to {pct(row.high)}. {used} of {row.evidence.length} tests
      count.{row.library_wins ? <> The winners alone average {pct(row.library_uplift)}.</> : null}
      {cases ? ` ${cases} of the ${row.evidence.length} ${cases === 1 ? "is a case study" : "are case studies"}, written up only because ${cases === 1 ? "it" : "they"} won.` : ""}
      {row.own_tests.length ? ` ${store} has already tested it (${row.own_tests.join(", ")}).` : ""}
      {" "}The chance that it helps here at all is {Math.round(row.p_better * 100)}%.
    </p>
  );
}

function EvidenceTables({ row }: { row: Row }) {
  const used = row.evidence.filter((e) => e.used), out = leftOut(row.evidence);
  const most = Math.max(...used.map((e) => Math.abs(e.points)), 0.01);
  return (
    <div className="two">
      <div>
        <h3>What counts</h3>
        {used.length === 0 ? <p>No usable test. The desk starts from 0% with a wide range.</p> : (
          <div className="scroll">
            <table className="tight">
              <thead><tr><th>Test</th><th>Store</th><th className="n">Measured</th><th className="n">Pulls by, points</th></tr></thead>
              <tbody>
                {used.map((e) => (
                  <tr key={e.test_id}>
                    <td>{e.test_id}{e.warning && <abbr title={REASON[e.warning]}> stopped early</abbr>}</td>
                    <td>{e.store}</td>
                    <td className="n">{pct(e.raw ?? 0)}</td>
                    <td className="n pull"><i className={e.points < 0 ? "neg" : ""} style={{ width: `${(Math.abs(e.points) / most) * 60}px` }} />
                      {points(e.points)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot><tr><td colSpan={3}>Together</td><td className="n"><b>{points(row.uplift * 100)}</b></td></tr></tfoot>
            </table>
          </div>
        )}
        <p className="muted">Big tests pull more. So do tests from this store, then from its own trade. All are pulled towards 0%,
          because most changes do little.</p>
      </div>
      <div>
        <h3>What was left out</h3>
        {out.length === 0 ? <p>Nothing. All tests of this change can be used.</p> : (
          <ul className="out">
            {out.map((e) => <li key={e.test_id}><b>{e.test_id}</b> {e.store}, measured {e.raw === null ? "nothing" : pct(e.raw)}<br />
              <span>{REASON[e.reason]}{e.reason === "split" ? ` ${splitText(e)}` : ""}</span></li>)}
          </ul>
        )}
      </div>
    </div>
  );
}

const splitText = (e: Evidence) => `${whole(e.visitors_a)} saw A and ${whole(e.visitors_b)} saw B.`;

const FIELDS: [keyof Counts, string][] = [["planned_visitors", "Planned visitors"], ["visitors_a", "Visitors A"], ["orders_a", "Orders A"],
  ["visitors_b", "Visitors B"], ["orders_b", "Orders B"]];
const PRESETS: [Preset, string][] = [["flat", "No difference"], ["win", "B clearly ahead"], ["broken", "Broken split"]];

function RecordForm({ row, desk, request, recorded, onRecorded }: { row: Row; desk: Desk; request: object; recorded: boolean; onRecorded: (csv: string, l: Learned) => void }) {
  const start = preset("flat", desk.store, row.exposure);
  const [counts, setCounts] = useState<Record<keyof Counts, string>>(texts(start));
  const [picked, setPicked] = useState<Preset | null>("flat");
  const [busy, setBusy] = useState(false);
  // One press is one test: the button opens again after an undo or a change of the numbers.
  const [changed, setChanged] = useState(false);
  const done = recorded && !changed;
  const [problems, setProblems] = useState<string[]>([]);
  const send = async () => {
    const n = Object.fromEntries(FIELDS.map(([k]) => [k, Number(counts[k].replace(/,/g, "") || NaN)])) as Counts;
    const bad = FIELDS.filter(([k]) => !Number.isInteger(n[k]) || n[k] < 0).map(([, name]) => `${name} must be a whole number.`);
    if (bad.length) { setProblems(bad); return; }
    setBusy(true);
    try {
      const d = await post<{ csv: string; learned: Learned }>("/api/record", { ...request, play: row.play, ...n });
      setProblems([]);
      setChanged(false);
      onRecorded(d.csv, d.learned);
    } catch (e) { setProblems(e instanceof Refused ? e.problems : [String(e)]); }
    setBusy(false);
  };
  return (
    <div className="record">
      <h3>The test ran at {desk.store.name}. What came back?</h3>
      <div className="chips" role="group" aria-label="Fill in a result">
        {PRESETS.map(([k, name]) => (
          <button key={k} aria-pressed={picked === k} onClick={() => { setPicked(k); setChanged(true); setProblems([]); setCounts(texts(preset(k, desk.store, row.exposure))); }}>{name}</button>
        ))}
        <span className="muted">fills in the numbers. Or type your own.</span>
      </div>
      <div className="fields">
        {FIELDS.map(([k, name]) => (
          <label className="field" key={k}><span>{name}</span>
            <input inputMode="numeric" value={counts[k]} onChange={(e) => { setPicked(null); setChanged(true); setCounts({ ...counts, [k]: e.target.value }); }} /></label>
        ))}
        <button className="main" disabled={busy || done} onClick={() => void send()}>{done ? "Recorded" : "Record result"}</button>
      </div>
      {problems.length > 0 && <div className="alert" role="alert"><ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul></div>}
    </div>
  );
}

const texts = (c: Counts) => Object.fromEntries(Object.entries(c).map(([k, v]) => [k, String(v)])) as Record<keyof Counts, string>;

function LearnedBox({ l, stale, show, onUndo, onRelease }: { l: Learned; stale: boolean; show: boolean; onUndo: () => void; onRelease: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (show) box.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [l]);
  const own = l.moves.find((m) => m.own)!;
  const others = l.moves.filter((m) => !m.own);
  const moved = others.filter((m) => pct(m.before, 2) !== pct(m.after, 2)).length;
  const less = others.every((m) => Math.abs(m.after - m.before) < Math.abs(own.after - own.before));
  return (
    <div className={`learned ${l.used ? "" : "refused"}`} ref={box} role="status">
      <h3>{stale ? `${l.test_id} is in the ledger` : l.used ? `What ${l.test_id} taught` : `${l.test_id} taught nothing`}</h3>
      {stale ? <p>The rules were changed after it was recorded. The estimate above uses the rules as they are now.</p> : l.used ? (
        <p>It measured {pct(l.raw ?? 0)}. Expect <b>{pct(own.after)}</b> at {l.store} now, {pct(own.before)} before.{" "}
          {!l.shared ? "This store is private, so no other store moved."
            : moved ? `${moved} other store${moved === 1 ? "" : "s"} moved as well${less ? ", by less" : ""}.` : "No other store moved."}
          {l.warning && ` ${REASON[l.warning]}`}</p>
      ) : <p>{REASON[l.reason]} It is kept in the ledger, no estimate moved, and the change can be tested again.</p>}
      {l.used && !stale && (
        <div className="scroll">
          <table className="tight">
            <thead><tr><th>Store</th><th className="n">Before</th><th className="n">After</th><th className="n extra">Moved, points</th><th className="n">Chance it helps</th></tr></thead>
            <tbody>{l.moves.map((m) => (
              <tr key={m.store} className={m.own ? "on" : ""}><td>{m.store}</td><td className="n">{pct(m.before, 2)}</td><td className="n">{pct(m.after, 2)}</td>
                <td className="n extra">{points((m.after - m.before) * 100)}</td><td className="n">{Math.round(m.p_better * 100)}%</td></tr>
            ))}</tbody>
          </table>
        </div>
      )}
      <div className="chips">
        <button onClick={onUndo}>Undo this result</button>
        <button className="main" onClick={onRelease}>Go to the release check</button>
      </div>
    </div>
  );
}
