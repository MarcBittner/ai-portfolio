import { useEffect, useState } from "react";
import * as api from "./api";
import type { Capability, Workspace } from "./types";

export default function Record({ w, c }: { w: Workspace; c: Capability }) {
  const [text, setText] = useState("");
  const [said, setSaid] = useState("");
  // The record speaks for one state of the data, so it goes when the data moves on.
  useEffect(() => { setText(""); setSaid(""); }, [w]);
  const write = async () => {
    try { setText((await api.ask<{ text: string }>("/api/record", w, c.id)).text); setSaid(""); } catch (e) { setSaid(e instanceof api.Refused ? e.problems.join(" ") : "Something went wrong on this page."); }
  };
  const copy = async () => { try { await navigator.clipboard.writeText(text); setSaid("Copied."); } catch { setSaid("The browser did not allow copying. Select the text instead."); } };
  const save = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
    a.download = "handoff-record.md";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  return <div className="box">
    <h3>The page both teams sign</h3>
    <p>What is proved and by which run, what must still be done and by when, and which risks Core takes on.</p>
    <div className="row"><button className="main" onClick={() => void write()}>Write the handoff record</button>{text && <><button onClick={() => void copy()}>Copy</button><button onClick={save}>Save as a file</button></>}</div>
    {said && <p role="status">{said}</p>}
    {text && <pre className="record">{text}</pre>}
  </div>;
}
