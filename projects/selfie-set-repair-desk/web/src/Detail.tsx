import { useEffect, useRef } from "react";
import { type Brief, LIMITS, type Photo, type Verdict } from "./rules";
import { day, faultText, keptText } from "./words";

interface Props { p: Photo; v: Verdict; b: Brief; close: () => void; takeOut: (out: boolean) => void; retype: (d: string) => void; drop?: () => void }

export default function Detail({ p, v, b, close, takeOut, retype, drop }: Props) {
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => { if (!box.current?.open) box.current?.showModal(); }, []);
  const k = v.kept.find((q) => q.photo === p), o = v.out.find((q) => q.photo === p), m = p.m;
  return (
    <dialog ref={box} onClose={close} onClick={(e) => e.target === box.current && box.current?.close()} aria-label={`Photo ${p.no}`}>
      <div className="detail">
        <img src={p.url} alt={`Photo ${p.no}`} />
        <div>
          <h3>Photo {p.no}</h3>
          <p className={k ? "fine" : "bad"}>{k ? `Counts. ${keptText(k)}.` : o!.faults.map((f) => faultText(f, b)).join(". ") + "."}</p>
          <dl>
            <dt>File</dt><dd>{p.file}</dd>
            <dt>Camera date</dt><dd>{m.camera ? `${day(m.camera)}, ${m.camera.slice(11, 16)}` : "none in the file"}</dd>
            <dt>Size</dt><dd>{m.width} × {m.height} pixels</dd>
            <dt>Faces</dt><dd>{m.faces ?? "not measured"}</dd>
            {!!m.faces && <><dt>Head</dt><dd>{Math.abs(m.yaw).toFixed(0)}° to their {m.yaw > 0 ? "left" : "right"}, {Math.abs(m.pitch).toFixed(0)}° {m.pitch > 0 ? "up" : "down"}</dd></>}
            <dt>Sharpness</dt><dd>{m.sharp}, at least {LIMITS.sharp}</dd>
            <dt>Light</dt><dd>{m.light} of 255, at least {LIMITS.dark}</dd>
          </dl>
          {p.tray === "old" && <label className="typed">Typed date <input type="date" value={p.typed ?? ""} onChange={(e) => retype(e.target.value)} /></label>}
          <div className="bar">
            <button type="button" onClick={() => takeOut(!p.out)}>{p.out ? "Put it back" : "Take it out of the set"}</button>
            {drop && <button type="button" onClick={drop}>Remove this photo</button>}
            <button type="button" className="main" onClick={() => box.current?.close()}>Close</button>
          </div>
          <p className="hint">Take a photo out when it shows somebody else. The page does not compare faces.</p>
        </div>
      </div>
    </dialog>
  );
}
