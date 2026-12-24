import { useEffect, useState } from "react";
import type { Home } from "../server/homes";
import type { Cost, Reading } from "../server/search";
import { api } from "./api";
import { Booking } from "./Booking";

type Listing = Home & { cost: Cost };

const money = (n: number) => `$${n.toLocaleString("en-US")}`;
const start = { kind: "rent", area: "", beds: "", max: "", pets: false, parking: false, down: "60000", rate: "6.5" };

export function Homes() {
  const [f, setF] = useState(start);
  const [homes, setHomes] = useState<Listing[]>([]);
  const [areas, setAreas] = useState<string[]>([]);
  const [picked, setPicked] = useState<Listing | null>(null);
  const [text, setText] = useState("2 bed to rent under $2,800 with a dog");
  const [reading, setReading] = useState("");

  useEffect(() => {
    const q = new URLSearchParams({ ...f, pets: f.pets ? "1" : "", parking: f.parking ? "1" : "" });
    let current = true;
    api<{ homes: Listing[]; areas: string[] }>(`/api/homes?${q}`).then(({ data }) => {
      if (!current) return;
      setHomes(data.homes);
      setAreas(data.areas);
      setPicked((p) => (p ? (data.homes.find((h) => h.id === p.id) ?? null) : null));
    });
    return () => void (current = false);
  }, [f]);

  async function ask() {
    setReading("Reading your search…");
    const { status, data } = await api<Reading & { error?: string }>("/api/ask", { text });
    if (status !== 200) return setReading(data.error ?? "Search failed.");
    const x = data.filters;
    setF({ ...f, kind: x.kind, area: x.area ?? "", beds: String(x.minBeds ?? ""), max: String(x.maxMonthly ?? ""), pets: !!x.pets, parking: !!x.parking });
    setReading(data.readBy === "model" ? `Read by a language model (${data.note}). Check the filters below.` : `Read by built-in rules. ${data.note}`);
  }

  const set = (patch: Partial<typeof start>) => setF({ ...f, ...patch });

  return (
    <>
      <div className="card">
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault();
            void ask();
          }}
        >
          <label className="grow">
            Say what you want
            <input value={text} maxLength={200} onChange={(e) => setText(e.target.value)} />
          </label>
          <button className="primary">Search in plain English</button>
        </form>
        {reading && <p className="note">{reading}</p>}
        <div className="row">
          <label>
            Rent or buy
            <select value={f.kind} onChange={(e) => set({ kind: e.target.value, max: "" })}>
              <option value="rent">Rent</option>
              <option value="buy">Buy</option>
            </select>
          </label>
          <label>
            Area
            <select value={f.area} onChange={(e) => set({ area: e.target.value })}>
              <option value="">Any</option>
              {areas.map((a) => (
                <option key={a}>{a}</option>
              ))}
            </select>
          </label>
          <label>
            Bedrooms
            <select value={f.beds} onChange={(e) => set({ beds: e.target.value })}>
              <option value="">Any</option>
              {[1, 2, 3, 4].map((n) => (
                <option key={n} value={n}>{`${n}+`}</option>
              ))}
            </select>
          </label>
          <label>
            Most per month ($)
            <input type="number" min="0" value={f.max} onChange={(e) => set({ max: e.target.value })} size={8} />
          </label>
          {f.kind === "buy" && (
            <>
              <label>
                Down payment ($)
                <input type="number" min="0" value={f.down} onChange={(e) => set({ down: e.target.value })} />
              </label>
              <label>
                Loan rate (%)
                <input type="number" min="0" step="0.1" value={f.rate} onChange={(e) => set({ rate: e.target.value })} />
              </label>
            </>
          )}
          <label className="check">
            <input type="checkbox" checked={f.pets} onChange={(e) => set({ pets: e.target.checked })} />
            Pets
          </label>
          <label className="check">
            <input type="checkbox" checked={f.parking} onChange={(e) => set({ parking: e.target.checked })} />
            Parking
          </label>
        </div>
      </div>
      <div className="split">
        <div className="card">
          <h2>{homes.length === 1 ? "1 home" : `${homes.length} homes`}, lowest monthly cost first</h2>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Per month</th>
                  <th></th>
                  <th>Home</th>
                  <th>Beds</th>
                  <th>Sq ft</th>
                  <th>Price</th>
                </tr>
              </thead>
              <tbody>
                {homes.map((h) => (
                  <tr key={h.id} className={picked?.id === h.id ? "pick" : ""}>
                    <td>
                      <b>{money(h.cost.total)}</b>
                    </td>
                    <td>
                      <button onClick={() => setPicked(h)}>Tour</button>
                    </td>
                    <td>
                      {h.street}
                      <div className="note">{h.area}</div>
                    </td>
                    <td>{h.beds}</td>
                    <td>{h.sqft}</td>
                    <td>{h.kind === "buy" ? money(h.price) : "rental"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        {picked ? (
          <Booking key={picked.id} home={picked} />
        ) : (
          <div className="card">
            <h2>Book a tour</h2>
            <p className="note">Press Tour on a home to see its monthly cost and the agent's open times.</p>
          </div>
        )}
      </div>
    </>
  );
}
