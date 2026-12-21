import { useEffect, useState } from "react";
import { api, fmt } from "./api";
import { BandChart } from "./components/BandChart";
import { SegmentBars } from "./components/SegmentBars";
import { SensitivitySlider } from "./components/SensitivitySlider";
import { StatusBadge } from "./components/StatusBadge";
import type { Anomaly, Detail, RootCause, Verdict } from "./types";

interface Props {
  table: string;
  metric: string;
  onBack: () => void;
  onChanged: () => void;
}

export function MonitorDetail({ table, metric, onBack, onChanged }: Props) {
  const [detail, setDetail] = useState<Detail | null>(null);
  const [sens, setSens] = useState<number | null>(null);
  const [picked, setPicked] = useState<Anomaly | null>(null);
  const [rca, setRca] = useState<RootCause | null>(null);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    api
      .detail(table, metric, sens ?? undefined)
      .then((d) => {
        if (!live) return;
        setDetail(d);
        if (sens === null) setSens(d.sensitivity);
        setPicked((p) => (p ? d.anomalies.find((a) => a.id === p.id) ?? null : d.anomalies[d.anomalies.length - 1] ?? null));
      })
      .catch((e) => live && setError(String(e)));
    return () => {
      live = false;
    };
  }, [table, metric, sens]);

  useEffect(() => {
    setRca(null);
    if (!picked) return;
    let live = true;
    api.rootCause(picked.id).then((r) => live && setRca(r)).catch((e) => live && setError(String(e)));
    return () => {
      live = false;
    };
  }, [picked?.id]);

  if (!detail || sens === null) return <main>{error ? <p className="error">{error}</p> : <p>Loading…</p>}</main>;

  const review = async (verdict: Exclude<Verdict, null>) => {
    if (!picked) return;
    await api.feedback(picked.id, verdict);
    setDetail({
      ...detail,
      anomalies: detail.anomalies.map((a) => (a.id === picked.id ? { ...a, verdict } : a)),
    });
    setPicked({ ...picked, verdict });
    onChanged();
  };

  const save = async () => {
    await api.save(table, metric, sens);
    setSaved(true);
    onChanged();
  };

  return (
    <main>
      <button className="link" onClick={onBack}>← All monitors</button>
      <h2>
        {table}.{metric} <span className="unit">({detail.unit})</span>
      </h2>
      <section className="card">
        <BandChart
          values={detail.values}
          lower={detail.lower}
          upper={detail.upper}
          anomalies={detail.anomalies}
          selected={picked?.id}
          onSelect={setPicked}
          label={`${table} ${metric} over the last seven weeks with its normal band`}
        />
        <p className="legend">Line: daily value. Shaded band: learned normal. Dots: days outside it.</p>
        <SensitivitySlider
          value={sens}
          onChange={(v) => {
            setSaved(false);
            setSens(v);
          }}
        />
        <p className="preview" role="status">
          At {Math.round(sens * 100)}% this monitor flags {detail.anomalies.length}{" "}
          {detail.anomalies.length === 1 ? "day" : "days"}.{" "}
          <button className="primary" onClick={save} disabled={saved || sens === detail.saved_sensitivity}>
            {saved || sens === detail.saved_sensitivity ? "Saved" : "Save sensitivity"}
          </button>
        </p>
      </section>
      <div className="two">
        <section className="card">
          <h3>Flagged days</h3>
          {detail.anomalies.length === 0 && <p>Nothing outside the normal band.</p>}
          <ul className="alist">
            {detail.anomalies.map((a) => (
              <li key={a.id}>
                <button className={a.id === picked?.id ? "alert-row on" : "alert-row"} onClick={() => setPicked(a)}>
                  <span>{a.date}</span>
                  <span>
                    {fmt(a.value)} vs {fmt(a.expected)}
                  </span>
                  <StatusBadge tone={a.verdict ? "muted" : "alert"}>
                    {a.verdict === "expected" ? "expected" : a.verdict === "issue" ? "real issue" : a.direction}
                  </StatusBadge>
                </button>
              </li>
            ))}
          </ul>
        </section>
        <section className="card">
          <h3>Why it moved</h3>
          {!picked && <p>Pick a flagged day.</p>}
          {picked && !rca && <p>Loading…</p>}
          {picked && rca && (
            <>
              <p className="summary">{rca.summary}</p>
              <SegmentBars rows={rca.segments} />
              <div className="actions">
                <button className={picked.verdict === "issue" ? "primary on" : "primary"} onClick={() => review("issue")}>
                  This is a real issue
                </button>
                <button className={picked.verdict === "expected" ? "ghost on" : "ghost"} onClick={() => review("expected")}>
                  This was expected
                </button>
              </div>
            </>
          )}
        </section>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
    </main>
  );
}
