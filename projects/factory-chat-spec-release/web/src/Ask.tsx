import { useEffect, useState } from "react";
import { api, told } from "./api";
import { CopyButton } from "./CopyButton";
import type { Both, Evaluation, Item, Side } from "./types";
import { addMessage, addSample, isSide, nextReply } from "./view";
import { useWords } from "./words";

type Props = { item: Item; ev: Evaluation; model: boolean; stale: boolean; change: (f: (i: Item) => Item, on?: string) => void; onAdded: () => void };

export function Ask({ item, ev, model, stale, change, onAdded }: Props) {
  const { w } = useWords();
  const [side, setSide] = useState<Side>("factory");
  const [text, setText] = useState("");

  async function add() {
    const said = text.trim();
    const next = addMessage(item, { side, date: new Date().toISOString().slice(0, 10), text: said });
    const id = next.messages[next.messages.length - 1].id;
    change(() => next);
    onAdded();
    setText("");
    if (model) await readWithModel(item.sku, id, said, change);
  }

  return (
    <div className="ask" id="draft">
      {(["factory", "client"] as const).map((to) => ev.drafts[to] && <Draft key={to} to={to} item={item} ev={ev} model={model} />)}
      <section className="box">
        <h3>{w("reply")}</h3>
        <div className="row samples">
          {(["factory", "client"] as const).map((s) => nextReply(item, s) && (
            <button key={s} className={ev.drafts[s] || (s === "factory" && !ev.drafts.client) ? "main" : ""} disabled={stale} onClick={(e) => {
              // The second half of a double click would skip a reply.
              if (e.detail > 1) return;
              change((i) => addSample(i, s));
              onAdded();
            }}>
              {w(s === "factory" ? "sample_f" : "sample_c")}
            </button>
          ))}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); void add(); }}>
          <label>{w("from")}{" "}
            <select value={side} onChange={(e) => isSide(e.target.value) && setSide(e.target.value)}>
              <option value="factory">{w("fac")}</option><option value="client">{w("client")}</option><option value="us">{w("us")}</option>
            </select>
          </label>
          <textarea rows={3} maxLength={4000} aria-label={w("reply_ph")} placeholder={w("reply_ph")} value={text} onChange={(e) => setText(e.target.value)} />
          <button disabled={!text.trim() || item.messages.length >= 250}>{w("add")}</button>
        </form>
        <p className="note">{w(model ? "model_on" : "no_model")}</p>
      </section>
    </div>
  );
}

/** False when the model gave no answer, so that a caller with more to read can stop. */
export async function readWithModel(sku: string, id: string, text: string, change: Props["change"]): Promise<boolean> {
  const put = (more: object) => change((i) => ({ ...i, messages: i.messages.map((m) => (m.id === id ? { ...m, ...more } : m)) }), sku);
  put({ trBy: "wait" });
  try {
    const r = await api.message(text);
    put({ tr: r.translation ?? undefined, trBy: r.translation ? r.label : r.note === "translation_refused" ? "refused" : "failed", readings: r.readings });
    return r.note !== "failed" && r.note !== "none";
  } catch {
    put({ trBy: "failed" });
    return false;
  }
}

function Draft({ to, item, ev, model }: { to: "factory" | "client"; item: Item; ev: Evaluation; model: boolean }) {
  const { w, b } = useWords();
  const plain = ev.drafts[to]!;
  const [send, mean] = to === "factory" ? [plain.zh, plain.en] : [plain.en, plain.zh];
  const [worded, setWorded] = useState<{ text: string; label: string | null; note: Both | null } | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => setWorded(null), [send]);

  async function word() {
    setBusy(true);
    const r = await api.draft(item, to).catch((e: Error) => ({ text: send, label: null, note: told(e) }));
    setWorded(r);
    setBusy(false);
  }
  const text = worded?.text ?? send;
  return (
    <section className="box draft">
      <h3>{w(to === "factory" ? "msg_factory" : "msg_client")}</h3>
      <pre lang={to === "factory" ? "zh" : "en"}>{text}</pre>
      <details><summary>{to === "factory" ? "In English" : "中文意思"}</summary><pre>{mean}</pre></details>
      <div className="row">
        <CopyButton text={text} />
        {model && <button disabled={busy} onClick={word}>{w("word_it")}</button>}
        <span className="note">{!worded ? w("template") : worded.label ? w("worded", { m: worded.label }) : w("word_refused", { w: b(worded.note) })}</span>
      </div>
    </section>
  );
}
