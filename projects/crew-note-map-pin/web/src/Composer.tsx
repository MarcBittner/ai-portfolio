import type { FeatureCollection } from "geojson";
import { useState } from "react";
import { call } from "./api";
import type { Note } from "./types";

const EXAMPLE = `{"type":"FeatureCollection","features":[
{"type":"Feature","properties":{"kind":"road","name":"Elm Street"},"geometry":{"type":"LineString","coordinates":[[8.000,45.000],[8.030,45.000]]}},
{"type":"Feature","properties":{"kind":"water","name":"Mill Brook"},"geometry":{"type":"LineString","coordinates":[[8.015,45.010],[8.015,44.990]]}},
{"type":"Feature","properties":{"id":"H-1","kind":"hydrant"},"geometry":{"type":"Point","coordinates":[8.004,45.0001]}},
{"type":"Feature","properties":{"id":"H-2","kind":"hydrant"},"geometry":{"type":"Point","coordinates":[8.012,45.0001]}},
{"type":"Feature","properties":{"id":"V-1","kind":"valve"},"geometry":{"type":"Point","coordinates":[8.017,45.0001]}}]}`;

type Props = {
  sample: boolean; spot: { lon: number; lat: number } | null; setSpot: (s: { lon: number; lat: number } | null) => void;
  onNote: (n: Note) => void; onMap: (m: FeatureCollection | null) => void;
};

export function Composer({ sample, spot, setSpot, onNote, onMap }: Props) {
  const [text, setText] = useState("");
  const [accuracy, setAccuracy] = useState("15");
  const [age, setAge] = useState("20");
  const [geo, setGeo] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const read = () => {
    const a = Number(accuracy), s = Number(age);
    if (!text.trim()) return setError("Write what the crew said first.");
    if (spot && !(accuracy && a >= 1 && a <= 5000)) return setError("Accuracy must be between 1 and 5,000 m.");
    if (spot && !(age && s >= 0 && s <= 86400)) return setError("The age must be between 0 and 86,400 seconds.");
    setError("");
    onNote({ id: `own-${Date.now()}`, text: text.trim(), fix: spot && { ...spot, accuracy: a, age: s }, own: true });
  };

  const use = async () => {
    let network: FeatureCollection;
    try {
      network = JSON.parse(geo);
    } catch {
      return setError("This is not valid JSON. Paste a GeoJSON FeatureCollection.");
    }
    setBusy(true);
    try {
      await call("/api/map", { network });
      setError("");
      setText("");
      onMap(network);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel">
      <h2>Write your own note</h2>
      <label>What the crew said
        <textarea rows={4} maxLength={600} value={text} onChange={(e) => setText(e.target.value)}
          placeholder={sample ? "Pipe is blocked on Ferry Road, half a mile north of the bridge" : "Hydrant leaking on Elm St, 400 m west of V-1"} /></label>
      <p>{spot ? <>Phone at <span className="num">{spot.lon.toFixed(5)}, {spot.lat.toFixed(5)}</span>. <button onClick={() => setSpot(null)}>Remove phone position</button></>
        : "Press the map where the phone was, or leave it out."}</p>
      {spot && <div className="pair">
        <label>Phone accuracy, m<input inputMode="numeric" value={accuracy} onChange={(e) => setAccuracy(e.target.value)} /></label>
        <label>Seconds before the note<input inputMode="numeric" value={age} onChange={(e) => setAge(e.target.value)} /></label></div>}
      {error && <p className="bad" role="alert">{error}</p>}
      <button className="primary" onClick={read}>Read this note</button>
      <details>
        <summary>Use your own map</summary>
        <p>GeoJSON in longitude and latitude. Points need <code>id</code> and <code>kind</code>. Lines need <code>name</code> and
          <code>kind</code>, which is <code>road</code> or <code>water</code>, and streams must run downstream. The map is sent with each
          request. The server keeps the last few in memory and writes none to disk.</p>
        <label>Your GeoJSON<textarea rows={6} value={geo} onChange={(e) => setGeo(e.target.value)} spellCheck={false} /></label>
        <label className="file">Or choose a file<input type="file" accept=".json,.geojson" onChange={(e) => {
          const f = e.target.files?.[0];
          if (!f) return;
          if (f.size > 1_400_000) return setError("That file is larger than 1.4 MB.");
          f.text().then(setGeo, () => setError("That file could not be read."));
        }} /></label>
        <div className="choices">
          <button onClick={() => setGeo(EXAMPLE)}>Fill in a small example</button>
          <button className="primary" disabled={busy || !geo.trim()} onClick={use}>Use this map</button>
        </div>
      </details>
      {!sample && <button onClick={() => onMap(null)}>Back to the sample map</button>}
    </section>
  );
}
