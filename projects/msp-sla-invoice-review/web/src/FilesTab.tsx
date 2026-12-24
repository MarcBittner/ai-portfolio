import { useState } from "react";
import { FILES, type FileName, type Work } from "./types";

const ABOUT: Record<FileName | "contract", string> = {
  tickets: "One row a ticket, with the result the provider reported: met, missed, excluded or empty.",
  events: "The ticket history. by: system, tech, user or it. event: message, status or priority. ref: a vendor case, an approval or the other ticket.",
  invoice: "One row a charge. kind: user, device, fixed or hours. ref: the work order for hours.",
  people: "Everyone in the directory. kind: person, shared or service. last_day only for leavers.",
  devices: "The Jamf and Intune inventory in one list. retired_on only for retired devices.",
  contract: "Contract terms and review dates.",
};
type Draft = Record<FileName | "contract", string>;

export default function FilesTab({ work, update, drafts }: { work: Work; update: (w: Work) => void; drafts: Partial<Draft> }) {
  const [draft, setDraft] = useState<Draft>(() => ({
    ...work.files, contract: JSON.stringify({ contract: work.contract, review: work.review }, null, 1), ...drafts,
  }));
  const [open, setOpen] = useState<keyof Draft>("tickets");
  const [wrong, setWrong] = useState("");
  const [shown, setShown] = useState(false);

  const load = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 4_000_000) return setWrong(`${f.name} is over 4 MB. Export one month at a time.`);
    const text = await f.text();
    setWrong("");
    edit(text);
  };
  // Kept outside this tab, so that text not yet sent is still here after a look at another tab.
  const edit = (text: string) => {
    drafts[open] = text;
    setShown(false);
    setDraft((d) => ({ ...d, [open]: text }));
  };
  const run = () => {
    let terms;
    try {
      terms = JSON.parse(draft.contract);
      if (!terms?.contract || !terms?.review) throw new Error("it needs the keys contract and review");
    } catch (e) {
      setOpen("contract");
      return setWrong(`The contract file is not readable: ${(e as Error).message}`);
    }
    setWrong("");
    setShown(true);
    for (const f of Object.keys(drafts) as (keyof Draft)[]) delete drafts[f];
    const { contract: _, ...files } = draft;
    update({ ...work, files, contract: terms.contract, review: terms.review });
  };
  return (
    <section>
      <div className="bar">
        <p>Edit, paste or upload your own export, then run the review. The server works on the files and keeps none of them.</p>
        <button onClick={run}>Run the review</button>
      </div>
      {wrong && <p className="alert" role="alert">{wrong}</p>}
      {shown && !wrong && <p className="muted">Sent. The answer is at the top of the page.</p>}
      <div className="fields">
        <label>File
          <select value={open} onChange={(e) => setOpen(e.target.value as keyof Draft)}>
            {[...FILES, "contract" as const].map((f) => <option key={f} value={f}>{f}{f === "contract" ? ".json" : ".csv"}</option>)}
          </select>
        </label>
        <label>Replace it with a file from your computer
          <input type="file" key={open} accept=".csv,.json,.txt" onChange={(e) => load(e.target.files?.[0])} />
        </label>
      </div>
      <p>{ABOUT[open]}</p>
      <textarea aria-label={`Content of ${open}`} spellCheck={false} wrap="off" value={draft[open]}
        onChange={(e) => edit(e.target.value)} />
    </section>
  );
}
