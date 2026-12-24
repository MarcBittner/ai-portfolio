import { useState } from "react";
import type { Result } from "./engine";
import { DateBox } from "./fields";
import type { Board } from "./types";
import { dealName, productNote, usd, when, type Advice } from "./view";

export function AsksTab({ board, result, advice, commit }: { board: Board; result: Result; advice: Advice | null; commit: (b: Board, title: string) => void }) {
  const [copied, setCopied] = useState("");
  const asks = advice?.asks;
  const note = asks ? productNote(board, result, asks) : "";
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(note);
      setCopied("Copied.");
    } catch {
      setCopied("The browser did not allow copying. Select the text below.");
    }
  };
  return (
    <>
      <section className="head"><div><h1>What to ask the Product team for, and by when</h1><p>For each missing part the whole region is planned again as if Product delivered it. A part that changes no date is not worth asking for this week.</p></div></section>
      {!asks ? <p className="quiet">Planning each part again…</p> : asks.length === 0 ? <p className="panel">Nothing is missing: every part these customers need is ready.</p> : <>
        <section className="panel"><div className="scroll"><table className="cards"><thead><tr><th>Missing part</th><th className="n">Money saved</th><th>Useful until</th><th>What it changes</th><th>Product's date</th></tr></thead><tbody>
          {asks.map((a) => {
            const c = board.capabilities.find((x) => x.id === a.cap)!;
            return (
              <tr key={a.cap}><td><strong>{a.name}</strong><small>{c.ownDays === null ? "Only Product can deliver it" : "The region could do it itself"}</small></td>
                <td className="n" data-label="Money saved">{a.saved ? usd(a.saved) : "–"}</td><td className="date" data-label="Useful until">{a.neededBy === null ? "–" : when(result, a.neededBy)}</td>
                <td data-label="What it changes"><div>{a.unblocks.length > 0 && <>Makes a date possible for {a.unblocks.map((id) => dealName(board, id)).join(", ")}{a.saved ? ". " : ", but too late to save the deal on today's plan. "}</>}
                  {a.helps.length > 0 ? `Brings forward ${a.helps.map((id) => dealName(board, id)).join(", ")}` : !a.unblocks.length && "No date moves"}</div></td>
                <td data-label="Product's date"><DateBox optional label={`Product's date for ${a.name}`} value={c.productDate}
                  onChange={(productDate) => commit({ ...board, capabilities: board.capabilities.map((x) => (x.id === a.cap ? { ...x, productDate } : x)) }, productDate ? `Product gave a date for ${a.name}` : `Product withdrew its date for ${a.name}`)} /></td></tr>
            );
          })}</tbody></table></div>
          <p className="quiet">Set or clear a date when Product answers, and the promises follow. “Useful until” is the last delivery day that still saves the same money.</p></section>
        <section className="panel"><div className="row between"><h2>Note to Product</h2><div className="row"><span role="status">{copied}</span><button className="primary" onClick={copy}>Copy the note</button></div></div><pre>{note}</pre></section></>}
    </>
  );
}
