import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { TicketDetail } from "./Clock";
import { download } from "./download";
import { usableDate } from "./engine/calendar";
import { evidenceCsv, letter } from "./engine/letter";
import { load } from "./engine/load";
import { reviewAll, type ProviderReview } from "./engine/review";
import type { Contract, RuleId } from "./engine/types";
import { advise, dayName, duration, money, monthName, percent, reviewDateIssue, RULES, survives } from "./engine/words";
import { FilesPanel, Problems } from "./Files";
import { restore, sampleDesk, save, type Desk, type GivenUp } from "./store";

const NOTHING: GivenUp = { dropped: [], conceded: [] };
const toggle = <T,>(list: T[], item: T) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);
const LETTER_BUTTON = {
  dispute: "Write the dispute notice",
  "too-late": "Write the service review note",
  correct: "Write the correction",
  accept: "Write the acceptance",
};

export function App() {
  const [desk, setDesk] = useState<Desk>(restore);
  const [filesOpen, setFilesOpen] = useState(false);
  const [picked, setPicked] = useState(false);
  const change = (part: Partial<Desk>) => setDesk((d) => ({ ...d, ...part }));
  useEffect(() => save(desk), [desk]);

  const loaded = useMemo(() => load(desk.inputs), [desk.inputs]);
  const { contract } = loaded;
  const reviews = useMemo(
    () =>
      contract
        ? reviewAll(contract, loaded.history, loaded.report, (name) => {
            const g = desk.givenUp[name] ?? NOTHING;
            return { today: desk.today, dropped: new Set(g.dropped), conceded: new Set(g.conceded) };
          })
        : [],
    [contract, loaded, desk.today, desk.givenUp],
  );
  const current = reviews.find((r) => r.terms.name === desk.selected) ?? reviews[0];

  return (
    <main>
      <header>
        <div>
          <h1>Provider SLA dispute desk</h1>
          <p className="lead">
            For the person who signs off the monthly reports of outside IT providers. It counts the month again from your own ticket history and the contract, and says which
            report to dispute, by when and for how much.
          </p>
          <p className="lead">
            <strong>{contract ? monthName(contract.month) : "No month loaded"}.</strong> {desk.own ? "Your own files, kept in this tab." : "All providers and tickets are invented."}{" "}
            {contract && "Pick a provider, press a ticket number to see both clocks, then write the notice."}
          </p>
        </div>
        <div className="row">
          <ReviewDate value={desk.today} onChange={(today) => change({ today })} />
          <button type="button" onClick={() => setFilesOpen((o) => !o)} aria-expanded={filesOpen}>
            Use your own files
          </button>
          <button
            type="button"
            onClick={() => {
              setDesk(sampleDesk());
              setPicked(false);
              setFilesOpen(false);
            }}
          >
            Reset sample data
          </button>
        </div>
      </header>

      {filesOpen && (
        <FilesPanel
          inputs={desk.inputs}
          onClose={() => setFilesOpen(false)}
          onApply={(inputs) => {
            change({ inputs, own: true, selected: null, givenUp: {} });
            setFilesOpen(false);
          }}
        />
      )}
      {loaded.problems.length > 0 && (
        <section className="card">
          <h2>Problems in the files</h2>
          <p>The review leaves these rows out. A ticket with a broken history keeps the provider's figure.</p>
          <Problems list={loaded.problems} />
        </section>
      )}
      {loaded.notes.map((n) => (
        <p key={n} className="note">
          {n}
        </p>
      ))}

      {contract && current && (
        <>
          <Overview reviews={reviews} contract={contract} current={current} onOpen={(selected) => {
              setPicked(true);
              change({ selected });
            }} />
          <Provider
            key={current.terms.name}
            review={current}
            contract={contract}
            today={desk.today}
            scrollTo={picked}
            givenUp={desk.givenUp[current.terms.name] ?? NOTHING}
            onGiveUp={(g) => change({ selected: current.terms.name, givenUp: { ...desk.givenUp, [current.terms.name]: g } })}
          />
        </>
      )}
    </main>
  );
}

/** Keeps a half typed year in the box and passes on only a date the review can count with. */
function ReviewDate({ value, onChange }: { value: string; onChange: (date: string) => void }) {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  return (
    <label>
      Review date{" "}
      <input
        type="date"
        min="2000-01-01"
        max="2099-12-31"
        value={draft}
        onChange={(e) => {
          setDraft(e.target.value);
          if (usableDate(e.target.value)) onChange(e.target.value);
        }}
        onBlur={() => setDraft(value)}
      />
    </label>
  );
}

/** The service level that decides the outcome, or the busiest one when none does. */
function headlineLevel(r: ProviderReview) {
  const active = r.levels.filter((l) => l.reported.total + l.contract.total > 0);
  return (
    active.find((l) => l.contract.tier !== l.reported.tier) ??
    active.find((l) => l.contract.failed) ??
    active.reduce<(typeof active)[number] | undefined>((a, b) => (a && a.contract.total >= b.contract.total ? a : b), undefined)
  );
}

function Overview(p: { reviews: ProviderReview[]; contract: Contract; current: ProviderReview; onOpen: (name: string) => void }) {
  const cash = (n: number) => money(n, p.contract.currency);
  return (
    <div className="scroll card flush">
      <table className="overview stack">
        <thead>
          <tr>
            <th>Provider</th>
            <th>Their report says</th>
            <th>Your ticket history says</th>
            <th>Credit by their report</th>
            <th>Credit by your history</th>
            <th>Last day to dispute</th>
            <th>Decision</th>
          </tr>
        </thead>
        <tbody>
          {p.reviews.map((r) => {
            const l = headlineLevel(r);
            const chosen = r === p.current;
            return (
              <tr key={r.terms.name} className={chosen ? "chosen" : ""}>
                <td>
                  <button type="button" className="link strong" aria-pressed={chosen} onClick={() => p.onOpen(r.terms.name)}>
                    {r.terms.name}
                  </button>
                  <div className="note">{r.terms.service}</div>
                </td>
                <td data-label="Their report says">{l ? `${l.level} ${percent(l.reported.percent)}` : "no tickets"}</td>
                <td data-label="Your ticket history says">
                  {l ? (
                    <strong className={l.contract.failed ? "bad" : ""}>
                      {l.level} {percent(l.contract.percent)}
                    </strong>
                  ) : (
                    "no tickets"
                  )}
                  {l?.required && <div className="note">required {l.required} %</div>}
                </td>
                <td data-label="Credit by their report" className="num">
                  {cash(r.offered)}
                </td>
                <td data-label="Credit by your history" className="num">
                  <strong>{cash(r.due)}</strong>
                  {r.decision === "too-late" && r.gain > 0 && <div className="note">window closed</div>}
                </td>
                <td data-label="Last day to dispute" className="nowrap">
                  {dayName(r.deadline)}
                </td>
                <td data-label="Decision">
                  <span className={`tag ${r.decision}`}>{advise(r, p.contract).label}</span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

interface ProviderProps {
  review: ProviderReview;
  contract: Contract;
  today: string;
  givenUp: GivenUp;
  onGiveUp: (g: GivenUp) => void;
  /** The reader picked this provider, so bring its decision into view. */
  scrollTo?: boolean;
}

function Provider({ review: r, contract, today, givenUp, onGiveUp, scrollTo }: ProviderProps) {
  const [open, setOpen] = useState<string | null>(null);
  const [showLetter, setShowLetter] = useState(false);
  const advice = advise(r, contract);
  const cash = (n: number) => money(n, contract.currency);
  const early = reviewDateIssue(today, r);
  const verdict = useRef<HTMLElement>(null);
  useEffect(() => {
    if (scrollTo) verdict.current?.scrollIntoView({ block: "nearest" });
  }, []);
  const anyGivenUp = givenUp.dropped.length + givenUp.conceded.length > 0;
  return (
    <>
      <section ref={verdict} className={`card verdict ${r.decision}`} aria-live="polite">
        <h2>{advice.title}</h2>
        <p>{advice.why}</p>
        {early && <p className="warn">{early}</p>}
        <div className="row">
          <button type="button" className="primary" aria-expanded={showLetter} onClick={() => setShowLetter((s) => !s)}>
            {showLetter ? "Hide the text" : LETTER_BUTTON[r.decision]}
          </button>
          {anyGivenUp && (
            <button type="button" onClick={() => onGiveUp(NOTHING)}>
              Claim everything again
            </button>
          )}
        </div>
        {showLetter && <Letter review={r} contract={contract} />}
      </section>

      <section className="card">
        <h3>Tickets where the report and your history disagree</h3>
        {r.tickets.some((t) => t.favour === "us") && (
          <p className="running-total" role="status">
            Credit with the tickets you still claim: <strong>{cash(r.due)}</strong>
            {r.decision === "too-late" && r.gain > 0 ? ", but the window has closed" : ""}
          </p>
        )}
        {r.tickets.length === 0 ? (
          <p>None. The tickets that could be judged have the same result in both.</p>
        ) : (
          <div className="scroll">
            <table className="tickets stack">
              <thead>
                <tr>
                  <th>Ticket</th>
                  <th>Their report</th>
                  <th>By the contract</th>
                  <th>Why</th>
                  <th>Your call</th>
                </tr>
              </thead>
              <tbody>
                {r.tickets.map((t) => (
                  <Fragment key={t.number}>
                    <tr className={t.standing ? "" : "given-up"}>
                      <td>
                        <button type="button" className="link strong" aria-expanded={open === t.number} onClick={() => setOpen(open === t.number ? null : t.number)}>
                          {t.number}
                        </button>
                        <div className="note">{t.title}</div>
                      </td>
                      <td data-label="Their report" className="nowrap">
                        {t.reported ? (
                          <>
                            {t.reported.level}, {duration(t.reported.minutes)}
                            <div className={t.reported.met ? "good" : "bad"}>{t.reported.met ? "met" : "missed"}</div>
                          </>
                        ) : (
                          "not in it"
                        )}
                      </td>
                      <td data-label="By the contract" className="nowrap">
                        {t.claimed.counted ? (
                          <>
                            {t.claimed.level}, {duration(t.claimed.minutes)}
                            <div className={t.claimed.met ? "good" : "bad"}>{t.claimed.met ? "met" : "missed"}, target {duration(t.claimed.target)}</div>
                          </>
                        ) : (
                          "does not count"
                        )}
                      </td>
                      <td data-label="Why">{t.rules.map((x) => RULES[x].name).join(". ")}</td>
                      <td data-label="Your call">
                        {t.favour === "provider" ? (
                          <span className="note">In their favour. Always corrected.</span>
                        ) : (
                          <button type="button" onClick={() => onGiveUp({ ...givenUp, conceded: toggle(givenUp.conceded, t.number) })}>
                            {t.conceded ? "Claim ticket again" : "Give up ticket"}
                          </button>
                        )}
                        {!t.standing && !t.conceded && <div className="note">Rested on a point you gave up.</div>}
                      </td>
                    </tr>
                    {open === t.number && (
                      <tr className="open">
                        <td colSpan={5}>
                          <TicketDetail t={t} review={r} contract={contract} />
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {r.unjudged.length > 0 && (
          <p className="note">
            {r.unjudged.length} not judged, so nothing is claimed on them:{" "}
            {r.unjudged
              .slice(0, 6)
              .map((u) => `${u.number} (${u.why})`)
              .join(", ")}
            {r.unjudged.length > 6 ? " and more" : ""}.
          </p>
        )}
      </section>

      {r.points.length > 0 && <PushBack review={r} contract={contract} givenUp={givenUp} onGiveUp={onGiveUp} />}

      <section className="card">
        <h3>Service levels</h3>
        <div className="scroll">
          <table className="stack">
            <thead>
              <tr>
                <th>Priority</th>
                <th>Required</th>
                <th>Their report</th>
                <th>Your history</th>
                <th>Credit due</th>
              </tr>
            </thead>
            <tbody>
              {r.levels.map((l) => (
                <tr key={l.level}>
                  <td>
                    <strong>{l.level}</strong>
                  </td>
                  <td data-label="Required" className="nowrap">{l.required === null ? "none" : `${l.required} %`}</td>
                  <td data-label="Their report" className="nowrap">
                    {l.reported.met} of {l.reported.total} ({percent(l.reported.percent)})
                  </td>
                  <td data-label="Your history" className="nowrap">
                    {l.contract.met} of {l.contract.total} ({percent(l.contract.percent)})
                  </td>
                  <td data-label="Credit due">
                    {cash(l.contract.credit)}
                    {l.contract.tier > 0 && <div className="note">{l.contract.tier} % of the monthly fee at this result</div>}
                    {l.contract.lowVolume && !l.contract.failed && l.contract.met < l.contract.total && (
                      <div className="note">
                        Fewer than {r.terms.lowVolume!.below} tickets, so {r.terms.lowVolume!.missesAllowed} missed is allowed.
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="note">
          Credits are a share of the {cash(r.terms.monthlyFee)} monthly fee, {r.terms.capPercent} % at most.
        </p>
      </section>

      {r.gaps.length > 0 && (
        <section className="card">
          <h3>Long waits that broke nobody's target</h3>
          <p>You cannot claim these. Each team kept its own time and the user still waited. Give one provider the lead, or change the contract.</p>
          <ul>
            {r.gaps.slice(0, 8).map((g) => (
              <li key={g.number}>
                <strong>{g.number}</strong> {g.title}: {duration(g.waited)} against a target of {duration(g.target)}.{" "}
                {Object.entries(g.byHolder)
                  .sort((a, b) => b[1] - a[1])
                  .map(([k, m]) => `${k} ${duration(m)}`)
                  .join(", ")}
                .
              </li>
            ))}
          </ul>
          {r.gaps.length > 8 && <p className="note">And {r.gaps.length - 8} more.</p>}
        </section>
      )}
    </>
  );
}

function PushBack({ review: r, contract, givenUp, onGiveUp }: Omit<ProviderProps, "today">) {
  const cash = (n: number) => money(n, contract.currency);
  const s = survives(r);
  const top = Math.max(...r.ladder, 1);
  const contested = r.tickets.filter((t) => t.favour === "us" && t.standing).length;
  return (
    <section className="card">
      <h3>If they push back</h3>
      {r.decision === "dispute" && r.gain > 0 && (
        <>
          <p>
            {s.open
              ? `The claim still holds after ${s.lost - 1} lost tickets, the most this check goes through.`
              : s.lost === 1
                ? `The claim rests on every one of its tickets: losing the wrong one of ${contested} ends it.`
                : `They must win back at least ${s.lost} of the ${contested} tickets before the claim is gone.`}{" "}
            Credit due if they win back the tickets that hurt you most:
          </p>
          <ol className="ladder">
            {r.ladder.map((c, k) => (
              <li key={k}>
                <span className="ladder-k">{k === 0 ? "none" : `${k} lost`}</span>
                <span className="ladder-track">
                  <span className="ladder-fill" style={{ width: `${(c / top) * 100}%` }} />
                </span>
                <span className="ladder-v">{cash(c)}</span>
              </li>
            ))}
          </ol>
        </>
      )}
      <div className="scroll">
        <table className="points stack">
          <thead>
            <tr>
              <th>Point of the contract</th>
              <th>What they will say</th>
              <th>Tickets</th>
              <th>Credit due without it</th>
              <th>Your call</th>
            </tr>
          </thead>
          <tbody>
            {r.points.map((p) => (
              <tr key={p.rule} className={p.dropped ? "given-up" : ""}>
                <td>
                  <strong>{RULES[p.rule].name}</strong>
                  <div className="note">
                    {RULES[p.rule].ours} {r.terms.clauses[p.rule]}
                  </div>
                </td>
                <td data-label="What they will say">{RULES[p.rule].theirs}</td>
                <td data-label="Tickets" className="num">
                  {p.tickets}
                </td>
                <td data-label="Credit due without it" className="num">
                  {cash(p.creditWithout)}
                </td>
                <td data-label="Your call">
                  <button type="button" onClick={() => onGiveUp({ ...givenUp, dropped: toggle<RuleId>(givenUp.dropped, p.rule) })}>
                    {p.dropped ? "Argue point again" : "Give up point"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Letter({ review, contract }: { review: ProviderReview; contract: Contract }) {
  const text = letter(review, contract);
  const [edited, setEdited] = useState<string | null>(null);
  const [copied, setCopied] = useState("");
  // A changed claim must not leave an old amount in the text.
  useEffect(() => {
    setEdited(null);
    setCopied("");
  }, [text]);
  const value = edited ?? text;
  const file = `${review.terms.name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}-${contract.month}`;
  return (
    <div className="letter">
      <textarea aria-label="Text to the provider" rows={18} value={value} onChange={(e) => setEdited(e.target.value)} />
      <div className="row">
        <button
          type="button"
          onClick={() =>
            navigator.clipboard
              ? navigator.clipboard.writeText(value).then(
                  () => setCopied("Copied."),
                  () => setCopied("The browser did not allow copying. Use the download."),
                )
              : setCopied("The browser did not allow copying. Use the download.")
          }
        >
          Copy the text
        </button>
        <button type="button" onClick={() => download(`${file}.txt`, value)}>
          Download the text
        </button>
        <button type="button" onClick={() => download(`${file}-evidence.csv`, evidenceCsv(review, contract))}>
          Download the evidence (CSV)
        </button>
        <span role="status">{copied}</span>
      </div>
      <p className="note">Written by fixed rules from the tickets below. Nothing is sent.</p>
    </div>
  );
}
