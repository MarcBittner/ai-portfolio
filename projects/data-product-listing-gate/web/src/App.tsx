import { useCallback, useEffect, useRef, useState } from "react";
import { getReview, getSample, Refused, type Inputs, type Label, type Review } from "./api";
import FilesPanel from "./FilesPanel";
import Matrix from "./Matrix";
import PlanPanel from "./PlanPanel";
import { CHIP, decide, HEADLINE, lateGrant, recall, remember, short } from "./view";

export default function App() {
  const [inputs, setInputs] = useState<Inputs | null>(null);
  const [review, setReview] = useState<Review | null>(null);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Refused | null>(null);
  const [fresh, setFresh] = useState(0);
  const turn = useRef(0);

  // Only the latest question may change the page: a slow older answer is dropped.
  const check = useCallback(async (next: Inputs): Promise<boolean> => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const r = await getReview(next);
      if (mine !== turn.current) return false;
      setInputs(next);
      setReview(r);
      setError(null);
      remember(next);
      setName((old) => (r.products.some((p) => p.name === old) ? old : (r.products[0]?.name ?? "")));
      return true;
    } catch (e) {
      if (mine === turn.current) setError(e as Refused);
      return false;
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const reset = useCallback(async () => {
    try {
      const sample = await getSample();
      if (await check(sample)) {
        setName("");
        setFresh((n) => n + 1);
      }
    } catch (e) {
      setError(e as Refused);
    }
  }, [check]);

  useEffect(() => {
    const kept = recall();
    if (kept) void check(kept).then((ok) => (ok ? undefined : reset()));
    else void reset();
  }, [check, reset]);

  if (!inputs || !review)
    return (
      <main>
        {error ? <p className="alert">{error.message} <button onClick={() => void reset()}>Try again</button></p> : <p>Reading the files…</p>}
      </main>
    );

  const product = review.products.find((p) => p.name === name) ?? review.products[0];
  const settle = (label: Label, category: string) =>
    void check({ ...inputs, files: { ...inputs.files, columns: decide(inputs.files.columns, product.name, label, category) } });

  return (
    <main>
      <header>
        <div>
          <h1>Data product listing gate</h1>
          <p>May this data product go on the marketplace? Compares what the catalog approved with what Unity Catalog lets people read.</p>
        </div>
        <div className="tools">
          <label>
            Review date
            <input type="date" value={inputs.as_of} onChange={(e) => e.target.value && void check({ ...inputs, as_of: e.target.value })} />
          </label>
          <button onClick={() => void reset()}>Reset sample data</button>
        </div>
      </header>

      {error && (
        <p className="alert" role="alert">
          {error.file && <strong>{error.file}, line {error.line}: </strong>}
          {error.message.replace(/\.$/, "")}. {error.file && "The page still shows the last files that could be read."}
        </p>
      )}

      {product ? (
        <>
          <nav aria-label="Data products">
            {review.products.map((p) => (
              <button key={p.name} className={`tab ${p.verdict}`} aria-pressed={p === product} onClick={() => setName(p.name)}>
                {p.name} <span>{CHIP[p.verdict]}</span>
              </button>
            ))}
          </nav>

          <section className={`verdict ${product.verdict}`} aria-live="polite" aria-busy={busy}>
            <h2>{HEADLINE[product.verdict](product.name)}</h2>
            <p>{product.text}</p>
          </section>

          <Matrix key={`${product.name}-${fresh}`} product={product} />

          {product.labels.length > 0 && (
            <section>
              <h2>Labels waiting for the data steward</h2>
              {product.labels.map((l) => (
                <div className="label" key={l.table + l.column}>
                  <p>
                    <code>{short(l.table)}.{l.column}</code>{" "}
                    {l.source === "lineage" && <>is built from <code>{l.origin}</code>, which is {l.categories.join(" and ")}. The catalog has no accepted label for the copy.</>}
                    {l.source === "tag" && <>is tagged {l.categories.join(" and ")} in Unity Catalog. The catalog has no accepted label for it.</>}
                    {l.source === "candidate" && <>is proposed as {l.categories.join(" and ")} in the catalog, but nobody accepted it.</>}
                    {" "}Until someone decides, it counts as {l.categories.join(" and ")}.
                  </p>
                  <div className="row">
                    <button disabled={busy} onClick={() => settle(l, l.categories.join(";"))}>Accept as {l.categories.join(" and ")}</button>
                    <button disabled={busy} onClick={() => settle(l, "None")}>Mark as not sensitive</button>
                  </div>
                </div>
              ))}
            </section>
          )}

          <PlanPanel
            key={`plan-${product.name}-${fresh}`}
            inputs={inputs}
            product={product}
            onLateGrant={() => check({ ...inputs, files: { ...inputs.files, sql: lateGrant(inputs.files.sql, product) } })}
            onRan={(files) => check({ ...inputs, files })}
          />

          {(product.notes.length > 0 || review.notes.length > 0) && (
            <section>
              <h2>Also worth knowing</h2>
              <ul>{[...product.notes, ...review.notes].map((n) => <li key={n}>{n}</li>)}</ul>
            </section>
          )}
        </>
      ) : (
        <p className="alert">No data product is named in catalog_columns.csv. Add at least one row with a data_product.</p>
      )}

      {review.outside.length > 0 && (
        <section>
          <h2>In clear outside any data product</h2>
          <ul>{review.outside.map((o) => <li key={o.who + o.table + o.column}>{o.who} reads <code>{o.table}.{o.column}</code>. {o.reason}</li>)}</ul>
        </section>
      )}

      <FilesPanel files={inputs.files} busy={busy} error={error} onCheck={(files) => check({ ...inputs, files })} />
    </main>
  );
}
