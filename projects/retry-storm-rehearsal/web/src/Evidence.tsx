import { useEffect, useState } from "react";
import ask from "./api";
import Chart from "./Chart";
import type { Measured } from "./types";
import { n } from "./view";

export default function Evidence() {
  const [m, setM] = useState<Measured | null>(null);
  useEffect(() => {
    ask<Measured>("measured").then(setM, () => setM(null));
  }, []);
  if (!m) return null;
  const healthyFrom = 10 + m.slow_s;
  const stuck = m.runs.find((r) => !r.capped)!;
  const after = stuck.worked.filter((_, i) => stuck.start[i] >= healthyFrom + 10);
  const worked = after.reduce((a, b) => a + b, 0) / after.length;
  const answered = stuck.measured.filter((_, i) => stuck.start[i] >= healthyFrom + 10).reduce((a, b) => a + b, 0);
  return (
    <section className="panel evidence">
      <h2>Does the replay tell the truth?</h2>
      <p>
        The sample failure was also played on real software: {m.where}, at 1/{m.scale} of the load, measured on {m.when}. In the run without a limit,
        gunicorn finished {n(worked)} calls a second after it was healthy again, and {answered === 0 ? "not one request got its answer" : `${n(answered)} requests got an answer`}.
      </p>
      <div className="pair">
        {m.runs.map((r) => (
          <Chart
            key={String(r.capped)}
            title={r.capped ? "With a limit on calls in flight" : "The sample as it is"}
            start={r.start}
            bands={[{ from: 10, to: healthyFrom, label: "4 times slower", tone: "fail" }]}
            lines={[
              { label: "replayed", values: r.replayed, color: "#257de0" },
              { label: "measured", values: r.measured, color: "#191919", dots: true },
            ]}
            top={300}
          />
        ))}
      </div>
      <p className="hint">Requests answered within 5 s, per second, scaled back to full load. These charts show the sample, not your input.</p>
    </section>
  );
}
