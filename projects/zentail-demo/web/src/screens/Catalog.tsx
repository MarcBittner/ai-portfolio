import { useCallback, useEffect, useState } from "react";
import {
  About,
  ApiError,
  ChannelInfo,
  Issue,
  Listing,
  Product,
  QueueView,
  Suggestion,
  get,
  patch,
  post,
} from "../api";
import { describeIssues, money, ms, toCents } from "../format";

interface Props {
  tick: number;
  queue: QueueView | null;
  onChange: () => void;
  about: About | null;
}

interface FixTarget {
  product: Product;
  channel: ChannelInfo;
  listing: Listing;
}

export function Catalog({ tick, queue, onChange, about }: Props) {
  const [products, setProducts] = useState<Product[]>([]);
  const [channels, setChannels] = useState<ChannelInfo[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [fixing, setFixing] = useState<{ sku: string; channel: string } | null>(null);

  const load = useCallback(async () => {
    const r = await get<{ products: Product[]; channels: ChannelInfo[] }>("/api/products");
    setProducts(r.products);
    setChannels(r.channels);
  }, []);

  useEffect(() => {
    void load();
  }, [load, tick]);

  const busy = (queue?.depth ?? 0) > 0;
  useEffect(() => {
    if (!busy) return;
    const id = window.setInterval(() => void load(), 1000);
    return () => window.clearInterval(id);
  }, [busy, load]);

  const publishAll = async () => {
    await post("/api/publish-all");
    onChange();
    void load();
  };

  const product = products.find((p) => p.sku === selected) ?? null;
  const target: FixTarget | null = (() => {
    if (!fixing) return null;
    const p = products.find((x) => x.sku === fixing.sku);
    const c = channels.find((x) => x.id === fixing.channel);
    const l = p?.listings[fixing.channel];
    return p && c && l && l.status === "error" ? { product: p, channel: c, listing: l } : null;
  })();

  return (
    <div data-t="catalog">
      <div className="toolbar">
        <button id="b-publish-all" className="primary" onClick={() => void publishAll()}>
          Publish whole catalog
        </button>
        {queue && (
          <span className="stat">
            {queue.depth} queued · {queue.listings_live} of {queue.listings_total} listings live · {queue.listing_errors} with errors ·{" "}
            {queue.rate_limit_waits} rate-limit waits
          </span>
        )}
      </div>

      <div className="channels">
        {channels.map((c) => (
          <div className="card" key={c.id} data-channel={c.id}>
            <h3>{c.name}</h3>
            <p className="muted">Invented marketplace</p>
            <ul>
              <li>
                Rate limit {c.rate_per_sec}/s, burst {c.burst}
              </li>
              <li>Title up to {c.title_max} characters</li>
              <li>Needs {c.required.filter((r) => r !== "title" && r !== "price_cents").join(", ")}</li>
            </ul>
          </div>
        ))}
      </div>

      <table className="grid">
        <thead>
          <tr>
            <th>SKU</th>
            <th>Product</th>
            <th>Price</th>
            <th>Qty</th>
            {channels.map((c) => (
              <th key={c.id}>{c.name}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {products.map((p) => (
            <tr key={p.sku} className={p.sku === selected ? "sel" : ""} data-sku={p.sku}>
              <td>{p.sku}</td>
              <td>
                <button className="link" data-edit={p.sku} onClick={() => setSelected(p.sku)}>
                  {p.title}
                </button>
              </td>
              <td>{money(p.price_cents)}</td>
              <td>{p.qty}</td>
              {channels.map((c) => {
                const l = p.listings[c.id];
                if (!l) return <td key={c.id}>-</td>;
                if (l.publishing) return <td key={c.id} className="busy">publishing...</td>;
                if (l.status === "live") return <td key={c.id} className="ok">live</td>;
                return (
                  <td key={c.id} className="bad">
                    <button
                      className="link"
                      data-fail={`${p.sku}:${c.id}`}
                      onClick={() => setFixing({ sku: p.sku, channel: c.id })}
                    >
                      error
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>

      {product && (
        <Editor
          key={product.sku}
          product={product}
          onSaved={() => {
            onChange();
            void load();
          }}
        />
      )}

      {target && (
        <FixPanel
          key={`${target.product.sku}:${target.channel.id}`}
          target={target}
          modelAvailable={about?.model_available ?? false}
          onDone={() => {
            setFixing(null);
            onChange();
            void load();
          }}
        />
      )}

      {queue && queue.recent.length > 0 && (
        <details open>
          <summary>Recent publish jobs</summary>
          <table className="grid small">
            <thead>
              <tr>
                <th>Job</th>
                <th>SKU</th>
                <th>Channel</th>
                <th>Status</th>
                <th>Rate waits</th>
                <th>Latency</th>
              </tr>
            </thead>
            <tbody>
              {queue.recent.slice(0, 12).map((j) => (
                <tr key={j.id}>
                  <td>{j.id}</td>
                  <td>{j.sku}</td>
                  <td>{j.channel}</td>
                  <td>{j.status}</td>
                  <td>{j.rate_waits}</td>
                  <td>{j.latency_ms == null ? "-" : ms(j.latency_ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </div>
  );
}

function Editor({ product, onSaved }: { product: Product; onSaved: () => void }) {
  const [title, setTitle] = useState(product.title);
  const [price, setPrice] = useState((product.price_cents / 100).toFixed(2));
  const [qty, setQty] = useState(String(product.qty));
  const [note, setNote] = useState("");

  const save = async () => {
    try {
      const r = await patch<{ queued: number }>(`/api/products/${product.sku}`, {
        title,
        price_cents: toCents(price),
        qty: parseInt(qty, 10),
      });
      setNote(`Saved. ${r.queued} publish jobs queued, one per channel.`);
      onSaved();
    } catch (e) {
      setNote(e instanceof ApiError ? `Rejected (${e.status})` : "Save failed");
    }
  };

  return (
    <section className="panel" data-t="editor">
      <h3>Edit {product.sku}</h3>
      <label>
        Title
        <input value={title} onChange={(e) => setTitle(e.target.value)} />
      </label>
      <label>
        Price ($)
        <input value={price} onChange={(e) => setPrice(e.target.value)} />
      </label>
      <label>
        Quantity
        <input value={qty} onChange={(e) => setQty(e.target.value)} />
      </label>
      <button id="p-save" className="primary" onClick={() => void save()}>
        Save
      </button>
      {note && <p className="note">{note}</p>}
    </section>
  );
}

function FixPanel({
  target,
  modelAvailable,
  onDone,
}: {
  target: FixTarget;
  modelAvailable: boolean;
  onDone: () => void;
}) {
  const { product, channel, listing } = target;
  const [useModel, setUseModel] = useState(false);
  const [sug, setSug] = useState<Suggestion | null>(null);
  const [msg, setMsg] = useState("");
  const jobId = listing.job_id;

  const suggest = async () => {
    if (jobId == null) return;
    setMsg("");
    setSug(await post<Suggestion>(`/api/jobs/${jobId}/suggest${useModel ? "?model=1" : ""}`));
  };

  const submit = async (fix: Record<string, string | number>, label: string) => {
    if (jobId == null) return;
    try {
      await post(`/api/jobs/${jobId}/fix`, { fix });
      setMsg(`${label} accepted. Retrying on all channels.`);
      onDone();
    } catch (e) {
      if (e instanceof ApiError && e.status === 422) {
        const issues = (e.body as { issues: Issue[] }).issues;
        setMsg(`${channel.name} refused the fix: ${describeIssues(issues)}`);
      } else {
        setMsg("The fix could not be applied.");
      }
    }
  };

  const retry = async () => {
    if (jobId == null) return;
    await post(`/api/jobs/${jobId}/retry`);
    setMsg("Retry queued.");
    onDone();
  };

  const firstField = listing.error?.[0]?.field ?? "title";
  const badFix: Record<string, string | number> = { [firstField]: firstField === "weight_g" ? -40 : "" };

  return (
    <section className="panel" data-t="fix">
      <h3>
        {product.title} on {channel.name}
      </h3>
      <p className="err" data-t="channel-error">
        {channel.name} says: {describeIssues(listing.error)}
      </p>
      <div className="row">
        <button id="fix-suggest" onClick={() => void suggest()}>
          Suggest fix
        </button>
        {modelAvailable && (
          <label className="inline">
            <input type="checkbox" checked={useModel} onChange={(e) => setUseModel(e.target.checked)} />
            Ask a model instead
          </label>
        )}
        <button id="fix-bad" onClick={() => void submit(badFix, "Bad fix")}>
          Submit a bad fix
        </button>
        <button id="fix-retry" onClick={() => void retry()}>
          Retry without a fix
        </button>
      </div>
      {sug && (
        <div className="suggest" data-t="suggestion">
          <p className="tier">{sug.tier}</p>
          <pre>{JSON.stringify(sug.proposal, null, 2)}</pre>
          <p className={sug.valid ? "ok" : "bad"}>
            {sug.valid
              ? `Checked against ${channel.name}'s rules: passes.`
              : `Checked against ${channel.name}'s rules: refused. ${describeIssues(sug.remaining_issues)}`}
          </p>
          <button id="fix-apply" className="primary" disabled={!sug.valid} onClick={() => void submit(sug.proposal, "Fix")}>
            Apply and retry
          </button>
        </div>
      )}
      {msg && <p className="note" data-t="fix-msg">{msg}</p>}
    </section>
  );
}
