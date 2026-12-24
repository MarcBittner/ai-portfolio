import { useEffect, useRef, useState } from "react";
import type { Home } from "../server/homes";
import type { Cost } from "../server/search";
import type { Tour } from "../server/tours";
import { api } from "./api";

type Days = { day: string; times: string[] }[];
type Reply = { tour?: Tour; repeated?: boolean; error?: string; openSlots?: { day: string; time: string }[] };

export function Booking({ home }: { home: Home & { cost: Cost } }) {
  const [days, setDays] = useState<Days>([]);
  const [slot, setSlot] = useState({ day: "", time: "" });
  const [name, setName] = useState("Sam Rivera");
  const [email, setEmail] = useState("sam@example.com");
  const [reply, setReply] = useState<Reply | null>(null);
  const [rival, setRival] = useState("");
  const [busy, setBusy] = useState(false);
  const last = useRef({ key: "", signature: "" });
  const panel = useRef<HTMLDivElement>(null);

  const loadSlots = () => api<{ days: Days }>(`/api/homes/${home.id}/slots`).then(({ data }) => setDays(data.days));
  useEffect(() => {
    void loadSlots();
    if (window.innerWidth <= 800) panel.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  async function book() {
    const signature = `${slot.day} ${slot.time} ${email}`;
    // The same details keep the same key, so a second press or a retry is not a second tour.
    if (last.current.signature !== signature) last.current = { key: `${home.id}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`, signature };
    setBusy(true);
    const { data } = await api<Reply>("/api/tours", { homeId: home.id, ...slot, name, email }, { "idempotency-key": last.current.key });
    setReply(data);
    setBusy(false);
    await loadSlots();
  }

  async function takeFirst() {
    const { status } = await api("/api/drill/rival", { homeId: home.id, ...slot });
    setRival(status === 201 ? `Another buyer just took ${slot.time}. Now press Book tour and see what you get.` : "That time is already taken.");
  }

  return (
    <div className="card" ref={panel}>
      <h2>{home.street}</h2>
      <div className="scroll">
        <table>
          <tbody>
            {home.cost.parts.map((p) => (
              <tr key={p.label}>
                <td>{p.label}</td>
                <td>${p.amount.toLocaleString("en-US")}</td>
              </tr>
            ))}
            <tr>
              <th>Per month</th>
              <th>${home.cost.total.toLocaleString("en-US")}</th>
            </tr>
          </tbody>
        </table>
      </div>
      <p className="note">Tour with {home.agent}</p>
      {days.map((d) => (
        <div key={d.day} style={{ marginBottom: 8 }}>
          <div className="note">{d.day}</div>
          <div className="row">
            {d.times.map((time) => (
              <button
                key={time}
                className={slot.day === d.day && slot.time === time ? "on" : ""}
                onClick={() => {
                  setSlot({ day: d.day, time });
                  setReply(null);
                  setRival("");
                }}
              >
                {time}
              </button>
            ))}
          </div>
        </div>
      ))}
      <div className="row">
        <label className="grow">
          Your name
          <input value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label className="grow">
          Email
          <input value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
      </div>
      <div className="row" style={{ marginTop: 10 }}>
        <button className="primary" disabled={!slot.time || busy} onClick={book}>
          Book tour
        </button>
        <button disabled={!slot.time || busy} onClick={takeFirst}>
          Let another buyer take this time first
        </button>
      </div>
      {rival && <p className="note">{rival}</p>}
      {reply?.tour && (
        <div className={reply.tour.status === "confirmed" ? "ok" : "alert"}>
          {reply.repeated ? "Already booked, nothing new was created: " : "Booked: "}
          <b>{reply.tour.id}</b>, {reply.tour.day} at {reply.tour.time} with {reply.tour.agent}.{" "}
          {reply.tour.status === "confirmed" ? "On the agent's calendar." : "Your time is held. The agent's calendar is not answering, so we will keep trying."}
        </div>
      )}
      {reply?.error && (
        <div className="error">
          {reply.error}
          {!!reply.openSlots?.length && (
            <div className="row" style={{ marginTop: 6 }}>
              {reply.openSlots.map((s) => (
                <button
                  key={s.day + s.time}
                  onClick={() => {
                    setSlot(s);
                    setReply(null);
                    setRival("");
                  }}
                >
                  {s.day} {s.time}
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
