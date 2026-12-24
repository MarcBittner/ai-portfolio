import type { Result } from "./types";
import { freeFrom, move } from "./view";

const proving = (b: Result["builds"][number], w: number) => b.built !== null && w + 1 > b.built && b.live !== null && w + 1 < b.live;

export function Order({ r, order, setOrder }: { r: Result; order: string[]; setOrder: (o: string[]) => void }) {
  const free = freeFrom(r.engineers, r.busy);
  return (
    <section>
      <h2>Build order for the engineers</h2>
      <p className="hint">One box per week. A number is the engineers on the build that week. A question mark is a week of proving it can be trusted. A dot is a week in which it is live and saving hours.</p>
      {r.builds.length === 0 && <p>No build is planned.</p>}
      {r.builds.length > 0 && <div className="weeks axis" aria-hidden>{r.engineers.map((_, w) => <span key={w}>{w + 1}</span>)}</div>}
      <ol className="builds">
        {r.builds.map((b, n) => (
          <li key={b.id}>
            <div className="row head">
              <b>{n + 1}. {b.name}</b>
              <span className="row">
                <button className="small quiet" disabled={n === 0} aria-label={`Move ${b.name} up`} onClick={() => setOrder(move(order, b.id, -1))}>Up</button>
                <button className="small quiet" disabled={n === r.builds.length - 1} aria-label={`Move ${b.name} down`} onClick={() => setOrder(move(order, b.id, 1))}>Down</button>
                <button className="small quiet" aria-label={`Take out ${b.name}`} onClick={() => setOrder(order.filter((i) => i !== b.id))}>Take out</button>
              </span>
            </div>
            <div className="weeks">
              {b.crew.map((c, w) => (
                <span key={w} title={`Week ${w + 1}`} className={c ? "crew" : b.live !== null && w + 1 >= b.live ? "live" : proving(b, w) ? "prove" : ""}>
                  {c || (b.live !== null && w + 1 >= b.live ? "•" : proving(b, w) ? "?" : "")}
                </span>
              ))}
            </div>
            {b.effect && <p className="effect">{b.effect}</p>}
            <p>
              {b.built === null ? "Not finished in this plan. " : b.live === null ? `Built in week ${b.built}, but never trusted. ` : b.live > r.engineers.length ? `Built in week ${b.built}, too late to help. ` : `Live from week ${b.live}. `}
              {b.why}
            </p>
          </li>
        ))}
      </ol>
      {r.hold.length > 0 && (
        <>
          <h3>On hold{free ? ` (some engineers come free from week ${free})` : ""}</h3>
          <ul className="hold">
            {r.hold.map((h) => (
              <li key={h.id}>
                <div className="row head">
                  <span><b>{h.name}</b> <small>{h.effort} engineer-weeks{h.asked_by && `, asked for by: ${h.asked_by}`}</small></span>
                  <button className="small quiet" aria-label={`Put ${h.name} first`} onClick={() => setOrder(h.put_first)}>Put first</button>
                </div>
                {h.effect && <p className="effect">{h.effect}</p>}
                <p>{h.reason}</p>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
