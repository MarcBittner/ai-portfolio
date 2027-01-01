import type { Brief, Dir, Photo, PhotoSet, Tray, Verdict } from "./rules";
import { DIRS } from "./rules";
import { faultText, keptText, TRAY } from "./words";

interface Props {
  set: PhotoSet; v: Verdict; b: Brief; open: (no: number) => void;
  own?: { add: (tray: Tray, files: File[]) => void; change: (no: number, p: Partial<Photo>) => void; busy: boolean };
}
const WAYS: Record<Dir, string> = { left: "Left", right: "Right", up: "Up", down: "Down" };

export default function Trays({ set, v, b, open, own }: Props) {
  const wants: Record<Tray, string> = { recent: `${b.recentMin} to ${b.recentMax}`, pose: `${b.poseMin} to ${b.poseMax}`, old: `${b.oldMin} to ${b.oldMax}` };
  return (
    <div className="trays">
      {(Object.keys(TRAY) as Tray[]).map((tray) => {
        const list = set.photos.filter((p) => p.tray === tray);
        return (
          <section key={tray} className="tray">
            <h3>{TRAY[tray]} <small>{v.kept.filter((k) => k.role === tray).length} count, the brief wants {wants[tray]}</small></h3>
            {own && <label className={own.busy ? "pick busy" : "pick"}>Add photos
              <input type="file" accept="image/jpeg,image/png,image/webp" multiple disabled={own.busy} onChange={(e) => { own.add(tray, [...(e.target.files ?? [])]); e.target.value = ""; }} /></label>}
            <ul>
              {list.map((p) => {
                const k = v.kept.find((q) => q.photo === p), o = v.out.find((q) => q.photo === p);
                return (
                  <li key={p.no} className={k ? "yes" : "no"}>
                    <button type="button" className="thumb" onClick={() => open(p.no)} aria-label={`Open photo ${p.no}`}>
                      <img src={p.url} alt="" loading="lazy" width={90} height={120} /><b>{p.no}</b>
                    </button>
                    <span>{k ? (k.role === tray ? "" : `Used under "${TRAY[k.role]}". `) + keptText(k) : faultText(o!.faults[0], b)}</span>
                    {own && tray === "old" && <label>Taken on <input type="date" value={p.typed ?? ""} onChange={(e) => own.change(p.no, { typed: e.target.value || undefined })} /></label>}
                    {own && tray === "pose" && <label>Turned <select value={p.asked ?? ""} onChange={(e) => own.change(p.no, { asked: (e.target.value || undefined) as Dir })}>
                      <option value="">not said</option>{DIRS.map((d) => <option key={d} value={d}>{WAYS[d]}</option>)}</select></label>}
                  </li>
                );
              })}
            </ul>
            {!list.length && <p className="none">No photos yet.</p>}
          </section>
        );
      })}
    </div>
  );
}
