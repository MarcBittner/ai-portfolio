import { useState } from "react";
import type { Limits } from "../engine/advice";

const MAX_MB = 100;

export type Pick = { near: File; far: File };

export function Own({ round, busy, problem, onCompare }: { round: number; busy: boolean; problem: string; onCompare: (p: Pick) => void }) {
  const [near, setNear] = useState<File | null>(null);
  const [far, setFar] = useState<File | null>(null);
  const [key, bump] = useState(0);
  const large = [near, far].find((f) => f && f.size > MAX_MB * 1e6);
  const swap = () => {
    setNear(far);
    setFar(near);
    bump(key + 1);
  };
  const slot = (label: string, hint: string, file: File | null, set: (f: File | null) => void) => (
    <label className="drop">
      <b>{label}</b><span>{hint}</span>
      <input key={key} type="file" accept=".pcap,.pcapng,.cap" onChange={(e) => set(e.target.files?.[0] ?? file)} />
      <span className="file">{file ? `${file.name}, ${(file.size / 1e6).toFixed(1)} MB` : "No file yet"}</span>
    </label>
  );
  return (
    <section className="card own">
      <h2>{round > 1 ? "Add the captures after the change" : "Compare your own two captures"}</h2>
      <p className="lead">The files stay in this browser tab. This page has no upload, and the server has no route that takes a file.</p>
      <div className="drops">
        {slot("Camera side", "before the tunnel or link", near, setNear)}
        {slot("Far side", "after it, near the viewer", far, setFar)}
      </div>
      <p className="row">
        <button type="button" className="primary" disabled={!near || !far || busy || !!large} onClick={() => onCompare({ near: near!, far: far! })}>{busy ? "Comparing…" : "Compare captures"}</button>
        <button type="button" disabled={!near && !far} onClick={swap}>Swap the two files</button>
      </p>
      {large && <p className="problem" role="alert">{large.name} is over {MAX_MB} MB. Cut it first: editcap -c 100000 in.pcap out.pcap</p>}
      {problem && <p className="problem" role="alert">{problem}</p>}
      <details open={round === 1}>
        <summary>How to take the captures</summary>
        <p>Start both, wait 30 seconds, stop both. Clocks and addresses may differ. Capture inside the tunnel or on the LAN side: outside it, the feed is encrypted.</p>
        <pre>tcpdump -i &lt;LAN interface&gt; -s 128 -w camera-side.pcap 'udp or icmp or icmp6'</pre>
        <p>RTP, SRT and MPEG-TS over UDP are read. For SRT and MPEG-TS use <code>-s 0</code>, or the frames cannot be counted.</p>
      </details>
    </section>
  );
}

export const OWN_LIMITS: Limits = { rttMs: 100, maxDelayMs: 1000, rttGuessed: true };
