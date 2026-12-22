import { useEffect, useState } from "react";
import type { PlaceRow } from "../../src/shared/types.js";
import { api } from "./api.js";

export function AudienceStep({ onSaved }: { onSaved: () => void }) {
  const [places, setPlaces] = useState<PlaceRow[]>([]);
  const [placeIds, setPlaceIds] = useState<string[]>(["c1", "c2", "c3"]);
  const [minVisits, setMinVisits] = useState(1);
  const [excludeOwnVisitors, setExclude] = useState(true);
  const [name, setName] = useState("Competitor regulars");
  const [size, setSize] = useState<number | null>(null);
  const [saved, setSaved] = useState("");
  const [error, setError] = useState("");

  useEffect(() => void api<{ places: PlaceRow[] }>("/api/places").then((d) => setPlaces(d.places), (e: Error) => setError(e.message)), []);
  useEffect(() => {
    let live = true;
    setSize(null);
    if (placeIds.length) {
      api<{ devices: number }>("/api/audiences/preview", { placeIds, minVisits, excludeOwnVisitors }).then(
        (d) => live && setSize(d.devices),
        (e: Error) => setError(e.message),
      );
    }
    return () => void (live = false);
  }, [placeIds, minVisits, excludeOwnVisitors]);

  async function save() {
    setError("");
    try {
      const a = await api<{ name: string; devices: number }>("/api/audiences", { name, spec: { placeIds, minVisits, excludeOwnVisitors } });
      setSaved(`Saved “${a.name}” with ${a.devices.toLocaleString()} devices. It is ready in step 3.`);
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <section id="audience" aria-labelledby="audience-h">
      <h2 id="audience-h">2. Build an audience from visits</h2>
      <fieldset>
        <legend>Visited any of</legend>
        {places.map((p) => (
          <label key={p.id}>
            <input type="checkbox" checked={placeIds.includes(p.id)} onChange={(e) => setPlaceIds(e.target.checked ? [...placeIds, p.id] : placeIds.filter((x) => x !== p.id))} />
            {p.name}
          </label>
        ))}
      </fieldset>
      <div className="row">
        <label>At least this many visits<input type="number" min={1} max={30} value={minVisits} onChange={(e) => setMinVisits(Math.min(30, Math.max(1, Math.trunc(Number(e.target.value)) || 1)))} /></label>
        <label><input type="checkbox" checked={excludeOwnVisitors} onChange={(e) => setExclude(e.target.checked)} />Leave out people who already visit your stores</label>
      </div>
      <p className="big" aria-live="polite">{!placeIds.length ? "Pick at least one place." : size === null ? "Counting…" : `${size.toLocaleString()} devices match`}</p>
      <div className="row">
        <label>Audience name<input value={name} maxLength={60} onChange={(e) => setName(e.target.value)} /></label>
        <button className="primary" onClick={save} disabled={!placeIds.length || !name.trim()}>Save audience</button>
      </div>
      {saved && <p role="status">{saved}</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}
