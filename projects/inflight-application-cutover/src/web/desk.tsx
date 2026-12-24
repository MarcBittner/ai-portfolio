import "./setup";
import * as Dialog from "@radix-ui/react-dialog";
import { StrictMode, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import useSWR, { useSWRConfig } from "swr";
import { showDate } from "../shared/dates";
import { isTask } from "../shared/items";
import { EXAMPLE, readPasted } from "../shared/paste";
import { partnerOf, PARTNERS, TODAY } from "../shared/partners";
import { api, ApiError, messageOf, workspace, type EmbedMessage, type Outcome, type PlanReply, type Rehearsal, type Row } from "./api";
import { Notice, Tag, type Tone } from "./parts";
import "./style.css";

const count = (number: number, noun: string) => `${number} ${noun}${number === 1 ? "" : "s"}`;

function stateOf(row: Row): { tone: Tone; text: string; reason: string } {
  if (row.next?.status === "SUBMITTED") return { tone: "good", text: "Submitted", reason: `Finished on the new form as ${row.next.id}.` };
  if (row.moved) return { tone: "good", text: "Moved", reason: `On the new form as ${row.next!.id}. The customer's old link opens it.` };
  if (row.old.status === "LOCKED") return { tone: "bad", text: "Interrupted", reason: "The move stopped halfway. The old form is locked and no answer is lost." };
  const { verdict, reason } = row.advice;
  return { MOVE: { tone: "info" as const, text: "Move", reason }, FINISH: { tone: "good" as const, text: "Let it finish", reason }, HOLD: { tone: "warn" as const, text: "Hold", reason } }[verdict];
}

const canMove = (row: Row) => row.old.status === "IN_PROGRESS" && row.advice.verdict !== "HOLD";

function Desk() {
  const [partnerId, setPartnerId] = useState(PARTNERS[0]!.id);
  const partner = partnerOf(partnerId)!;
  const [closing, setClosing] = useState<Record<string, string>>({});
  const closes = closing[partnerId] ?? partner.oldFormCloses;
  const [chosen, setChosen] = useState<Record<string, boolean>>({});
  const [openId, setOpenId] = useState<string | null>(null);
  const [rehearsal, setRehearsal] = useState<Rehearsal>("none");
  const [outcomes, setOutcomes] = useState<Outcome[] | null>(null);
  const [message, setMessage] = useState<{ tone: Tone; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  // Counts what this page changed, so the customer's form beside it loads again.
  const [round, setRound] = useState(0);
  const lastBoot = useRef<string | null>(null);

  const { mutate: mutateAll } = useSWRConfig();
  const { data, error } = useSWR<PlanReply, Error>(
    closes ? `/api/plan?partner=${partnerId}&closes=${closes}` : null,
    (url: string) => api<PlanReply>(url),
    { keepPreviousData: true, dedupingInterval: 0 },
  );
  // Every closing date and partner has its own cached plan. After a change all of them are out of date.
  const refresh = () => mutateAll((key) => typeof key === "string" && key.startsWith("/api/plan"), undefined, { revalidate: true });

  useEffect(() => {
    if (!data) return;
    if (lastBoot.current && lastBoot.current !== data.boot) {
      setOutcomes(null);
      setChosen({});
      setRound((each) => each + 1);
      setMessage({ tone: "warn", text: "The server was restarted, so the sample data is back as it was at the start." });
    }
    lastBoot.current = data.boot;
  }, [data]);

  const rows = (data?.rows ?? []).filter((row) => row.old.partner === partnerId);
  const open = rows.find((row) => row.old.id === openId) ?? rows[0];
  const isChosen = (row: Row) => canMove(row) && (chosen[row.old.id] ?? row.advice.verdict === "MOVE");
  const toMove = rows.filter(isChosen);
  const waiting = rows.filter((row) => row.old.status === "IN_PROGRESS" || row.old.status === "SUBMITTED");
  const verdicts = (verdict: string) => waiting.filter((row) => row.advice.verdict === verdict).length;

  const act = async (work: () => Promise<void>) => {
    setBusy(true);
    setMessage(null);
    try {
      await work();
    } catch (problem) {
      setMessage({ tone: "bad", text: messageOf(problem) });
    }
    await refresh().catch(() => undefined);
    setRound((each) => each + 1);
    setBusy(false);
  };

  const move = (list: Row[], how: Rehearsal) =>
    act(async () => {
      setOutcomes(null);
      const reply = await api<{ outcomes: Outcome[] }>("/api/move", { rehearsal: how, items: list.map((row) => ({ id: row.old.id, revision: row.old.revision })) });
      setOutcomes(reply.outcomes);
      setRehearsal("none");
      const stopped = reply.outcomes.find((outcome) => outcome.result !== "moved");
      setOpenId((stopped ?? reply.outcomes[0]!).id);
    });

  return (
    <div className="mx-auto max-w-[1400px] px-4 py-5 sm:px-6">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <p className="mr-auto text-sm font-semibold text-quiet">Business account onboarding, old API to new API</p>
        <div className="flex flex-wrap gap-1" role="group" aria-label="Partner">
          {PARTNERS.map((each) => (
            <button
              key={each.id}
              className={`btn ${each.id === partnerId ? "btn-main" : ""}`}
              aria-pressed={each.id === partnerId}
              onClick={() => {
                setPartnerId(each.id);
                setOutcomes(null);
                setMessage(null);
                setOpenId(null);
              }}
            >
              {each.name}
            </button>
          ))}
        </div>
        <button
          className="btn"
          disabled={busy}
          onClick={() =>
            act(async () => {
              await api("/api/reset", {});
              setOutcomes(null);
              setChosen({});
              setClosing({});
              setOpenId(null);
              setRehearsal("none");
            })
          }
        >
          Reset sample data
        </button>
      </header>

      <h1 className="mt-4 max-w-4xl text-2xl leading-snug font-semibold">
        {data
          ? waiting.length
            ? `${count(waiting.length, "business application")} at ${partner.name} ${waiting.length === 1 ? "is" : "are"} still on the old form. Move ${verdicts("MOVE")} to the new one now, let ${verdicts("FINISH")} finish, hold ${verdicts("HOLD")}.`
            : `No business application at ${partner.name} is on the old form any more.`
          : "Loading the open applications…"}
      </h1>

      <div className="mt-4 flex flex-wrap items-end gap-3">
        <label className="text-sm">
          Old form closes on
          <input
            type="date"
            className="field mt-0.5"
            min={TODAY}
            value={closes}
            onChange={(event) => {
              setClosing({ ...closing, [partnerId]: event.target.value });
              setChosen({});
            }}
          />
        </label>
        <label className="min-w-0 text-sm">
          What goes wrong during the move
          <select className="field mt-0.5" value={rehearsal} onChange={(event) => setRehearsal(event.target.value as Rehearsal)}>
            <option value="none">Nothing</option>
            <option value="customer-saves">The first customer saves on the old form</option>
            <option value="answer-lost">The new API's first answer is lost</option>
          </select>
        </label>
        <button className="btn btn-main" disabled={busy || !toMove.length} onClick={() => move(toMove, rehearsal)}>
          {busy ? "Working…" : `Move ${count(toMove.length, "application")}`}
        </button>
        <Paste
          partner={partnerId}
          added={(id) => {
            setOpenId(id);
            void refresh();
          }}
        />
        <p className="text-sm text-quiet">Today in this sample: {showDate(TODAY)}</p>
      </div>

      <div className="mt-4 grid gap-3">
        {error && <Notice tone="bad">{messageOf(error)}</Notice>}
        {message && <Notice tone={message.tone}>{message.text}</Notice>}
        {outcomes && <Outcomes outcomes={outcomes} rows={rows} busy={busy} finish={(row) => move([row], "none")} show={setOpenId} />}
      </div>

      <div className="mt-4 grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,25rem)]">
        <div className="grid min-w-0 gap-5">
          <section className="box overflow-x-auto">
            <table className="w-full min-w-[34rem] text-sm">
              <caption className="sr-only">Open applications and what to do with each</caption>
              <thead className="border-b border-line text-quiet">
                <tr>
                  <th className="cell w-8 font-medium"><span className="sr-only">Move</span></th>
                  <th className="cell font-medium">Application</th>
                  <th className="cell font-medium">Advice</th>
                  <th className="cell text-right! font-medium">To do on old form</th>
                  <th className="cell text-right! font-medium">To do on new form</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {rows.map((row) => {
                  const state = stateOf(row);
                  const left = row.newItems.filter(isTask).length;
                  return (
                    <tr key={row.old.id} className={row === open ? "bg-brand-soft" : ""}>
                      <td className="cell">
                        <input
                          type="checkbox"
                          className="mt-0.5 size-4"
                          aria-label={`Move ${row.old.legal_name}`}
                          disabled={!canMove(row)}
                          checked={isChosen(row)}
                          onChange={(event) => setChosen({ ...chosen, [row.old.id]: event.target.checked })}
                        />
                      </td>
                      <td className="cell">
                        <button className="link text-left" aria-pressed={row === open} onClick={() => setOpenId(row.old.id)}>
                          {row.old.legal_name}
                        </button>
                        <p className="mt-0.5 text-quiet">{state.reason}</p>
                      </td>
                      <td className="cell">
                        <Tag tone={state.tone}>{state.text}</Tag>
                      </td>
                      <td className="cell text-right! tabular-nums">{row.moved ? "–" : row.advice.leftOld}</td>
                      <td className="cell text-right! tabular-nums">{row.next ? left : "–"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </section>
          {open && (
            <CarryOver
              row={open}
              busy={busy}
              finish={() => move([open], "none")}
              back={() =>
                act(async () => {
                  await api(`/api/applications/${open.old.id}/move-back`, {});
                  setOutcomes(null);
                  setMessage({ tone: "good", text: `${open.old.legal_name} is back on the old form, with every answer it had.` });
                })
              }
              deliver={(reference) =>
                act(async () => {
                  const reply = await api<{ recorded: boolean; application: string }>("/api/provider/callback", { reference, result: "APPROVED" });
                  setMessage({ tone: "good", text: `The provider answered for ${reference}. It was recorded on ${reply.application}.` });
                })
              }
            />
          )}
        </div>
        {open && <CustomerForm key={open.old.id} row={open} round={round} saved={() => void refresh()} />}
      </div>

      <footer className="mt-8 flex flex-wrap gap-4 text-sm text-quiet">
        <a className="link" href="/contracts/v1" target="_blank" rel="noreferrer">Old API contract</a>
        <a className="link" href="/contracts/v2" target="_blank" rel="noreferrer">New API contract</a>
        <span>All partners, businesses and people are invented.</span>
      </footer>
    </div>
  );
}

const RESULT: Record<Outcome["result"], { tone: Tone; text: string }> = {
  moved: { tone: "good", text: "Moved" },
  changed: { tone: "warn", text: "Not moved" },
  interrupted: { tone: "bad", text: "Interrupted" },
  refused: { tone: "warn", text: "Refused" },
};

function Outcomes(props: { outcomes: Outcome[]; rows: Row[]; busy: boolean; finish: (row: Row) => void; show: (id: string) => void }) {
  const moved = props.outcomes.filter((outcome) => outcome.result === "moved").length;
  return (
    <section className="box p-4" aria-live="polite">
      <h2 className="font-semibold">{moved} of {props.outcomes.length} moved</h2>
      <ul className="mt-2 grid gap-2 text-sm">
        {props.outcomes.map((outcome) => {
          const row = props.rows.find((each) => each.old.id === outcome.id);
          return (
            <li key={outcome.id} className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <Tag tone={RESULT[outcome.result].tone}>{RESULT[outcome.result].text}</Tag>
              <button className="link" onClick={() => props.show(outcome.id)}>{outcome.name}</button>
              <span className="min-w-0">
                {outcome.text} {outcome.changes?.length ? <strong>{outcome.changes.join("; ")}.</strong> : null}
              </span>
              {outcome.result === "interrupted" && row?.old.status === "LOCKED" && (
                <button className="btn" disabled={props.busy} onClick={() => props.finish(row)}>Finish the move</button>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

const HOW: Record<Row["notes"][number]["how"], Tone> = { carried: "good", "worked out": "info", asked: "warn", "not used": "plain" };

function CarryOver({ row, busy, finish, back, deliver }: { row: Row; busy: boolean; finish: () => void; back: () => void; deliver: (reference: string) => void }) {
  const checks = row.moved ? row.next!.checks : row.old.people.flatMap((person) => (person.check ? [person.check] : []));
  const pending = row.old.status === "LOCKED" ? undefined : checks.find((check) => check.status === "PENDING");
  return (
    <section className="box min-w-0">
      <div className="flex flex-wrap items-center gap-2 p-3">
        <h2 className="mr-auto font-semibold">What happens to the answers of {row.old.legal_name}</h2>
        {row.old.status === "LOCKED" && <button className="btn btn-main" disabled={busy} onClick={finish}>Finish the move</button>}
        {pending && <button className="btn" disabled={busy} onClick={() => deliver(pending.reference)}>Deliver the provider's late answer</button>}
        {row.moved && row.next!.status === "OPEN" && <button className="btn" disabled={busy} onClick={back}>Move back to the old form</button>}
      </div>
      {row.notes.length === 0 ? (
        <p className="border-t border-line p-3 text-sm">Nothing can be carried over: the new API has no entity type for a trust.</p>
      ) : (
        <div className="overflow-x-auto border-t border-line">
          <table className="w-full min-w-[42rem] text-sm">
            <thead className="border-b border-line text-quiet">
              <tr>
                <th className="cell font-medium">On the old API</th>
                <th className="cell font-medium">On the new API</th>
                <th className="cell font-medium">Result</th>
                <th className="cell font-medium">Why</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {row.notes.map((note) => (
                <tr key={note.from + note.to}>
                  <td className="cell">{note.from}</td>
                  <td className="cell">
                    <code className="text-xs whitespace-nowrap">{note.to}</code>
                    <span className="block text-quiet">{note.value}</span>
                  </td>
                  <td className="cell"><Tag tone={HOW[note.how]}>{note.how}</Tag></td>
                  <td className="cell">{note.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function CustomerForm({ row, round, saved }: { row: Row; round: number; saved: () => void }) {
  const onOld = !row.moved && row.old.status !== "LOCKED";
  const [preview, setPreview] = useState(true);
  const [height, setHeight] = useState(420);
  const frame = useRef<HTMLIFrameElement>(null);
  const link = `/embed.html?application=${encodeURIComponent(row.old.id)}&workspace=${workspace}`;

  useEffect(() => {
    const listen = (event: MessageEvent<EmbedMessage>) => {
      if (event.origin !== location.origin || event.source !== frame.current?.contentWindow || event.data?.source !== "application-form") return;
      if (event.data.type === "height") setHeight(event.data.height);
      else saved();
    };
    window.addEventListener("message", listen);
    return () => window.removeEventListener("message", listen);
  });

  return (
    <section className="min-w-0">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <h2 className="mr-auto font-semibold">What the customer sees</h2>
        <a className="link" href={link} target="_blank" rel="noreferrer">Open the customer's link</a>
      </div>
      {onOld && (
        <div className="mb-2 flex gap-1" role="group" aria-label="Form to show">
          <button className={`btn flex-1 ${preview ? "btn-main" : ""}`} aria-pressed={preview} onClick={() => setPreview(true)}>New form, preview</button>
          <button className={`btn flex-1 ${preview ? "" : "btn-main"}`} aria-pressed={!preview} onClick={() => setPreview(false)}>Old form, today</button>
        </div>
      )}
      <iframe
        ref={frame}
        key={`${round}-${onOld && preview}`}
        title={`Application form of ${row.old.legal_name}`}
        src={onOld && preview ? `${link}&preview=1` : link}
        className="box block w-full"
        style={{ height: height + 2 }}
      />
    </section>
  );
}

function Paste({ partner, added }: { partner: string; added: (id: string) => void }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState(() => JSON.stringify(EXAMPLE, null, 2));
  const [errors, setErrors] = useState<string[]>([]);
  const submit = async () => {
    let application: unknown;
    try {
      application = JSON.parse(text);
    } catch (problem) {
      return setErrors([`This is not valid JSON. ${messageOf(problem)}`]);
    }
    const local = readPasted(application, partner, "own");
    if ("errors" in local) return setErrors(local.errors);
    try {
      const { id } = await api<{ id: string }>("/api/applications", { partner, application });
      setErrors([]);
      setOpen(false);
      added(id);
    } catch (problem) {
      setErrors([messageOf(problem), ...(problem instanceof ApiError ? problem.details : [])]);
    }
  };
  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger className="btn">Paste an application</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-ink/50" />
        <Dialog.Content className="box fixed top-1/2 left-1/2 grid max-h-[92vh] w-[min(42rem,94vw)] -translate-1/2 gap-3 overflow-y-auto p-5">
          <Dialog.Title className="text-lg font-semibold">Paste an application</Dialog.Title>
          <Dialog.Description className="text-sm text-quiet">
            JSON in the shape of the old API. This one works as it is. Change it and see what the new form would ask. It stays in memory until you reset.
          </Dialog.Description>
          <textarea className="field h-80 font-mono text-xs!" spellCheck={false} aria-label="Application as JSON" value={text} onChange={(event) => setText(event.target.value)} />
          {errors.length > 0 && (
            <Notice tone="bad">
              <ul>{errors.map((error) => <li key={error} className="break-words">{error}</li>)}</ul>
            </Notice>
          )}
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-main" onClick={submit}>Add to the list</button>
            <Dialog.Close className="btn">Cancel</Dialog.Close>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Desk />
  </StrictMode>,
);
