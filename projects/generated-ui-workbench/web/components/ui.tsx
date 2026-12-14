import { memo, type ReactNode } from "react";
import { TONES, type Tone } from "../core/schema";
import { useProducts } from "../api";

const toneStyle = (t?: string) => {
  const tone = TONES[(t as Tone) ?? "neutral"] ?? TONES.neutral;
  return { background: tone.bg, color: tone.fg };
};

export function Card({ children }: { children?: ReactNode }) {
  return <section className="ui-card">{children}</section>;
}

export function Stack({ gap = "md", children }: { gap?: string; children?: ReactNode }) {
  return <div className={`ui-stack gap-${gap}`}>{children}</div>;
}

export function Heading({ text, level = 2 }: { text: string; level?: number }) {
  const Tag = `h${Math.min(Math.max(level, 1), 4)}` as "h1";
  return <Tag className="ui-heading">{text}</Tag>;
}

export function Text({ text }: { text: string }) {
  return <p className="ui-text">{text}</p>;
}

export function TextField({ label, type = "text", placeholder }: { label?: string; type?: string; placeholder?: string }) {
  const field = <input className="ui-input" type={type} placeholder={placeholder} />;
  return label ? (
    <label className="ui-field">
      <span>{label}</span>
      {field}
    </label>
  ) : (
    field
  );
}

export function Button({ label, ariaLabel, icon = "none", tone }: { label?: string; ariaLabel?: string; icon?: string; tone?: string }) {
  const glyph = icon === "trash" ? "🗑" : icon === "plus" ? "+" : "";
  return (
    <button type="button" className="ui-button" style={toneStyle(tone ?? "primary")} aria-label={label ? undefined : ariaLabel}>
      {glyph && <span aria-hidden="true">{glyph}</span>} {label}
    </button>
  );
}

export function Badge({ text, tone }: { text: string; tone?: string }) {
  return (
    <span className="ui-badge" style={toneStyle(tone)}>
      {text}
    </span>
  );
}

export function DataTable({ caption }: { source?: string; caption?: string }) {
  const q = useProducts();
  return (
    <table className="ui-table">
      {caption && <caption>{caption}</caption>}
      <thead>
        <tr>
          <th scope="col">SKU</th>
          <th scope="col">Name</th>
          <th scope="col">Price</th>
          <th scope="col">Stock</th>
        </tr>
      </thead>
      <tbody>
        {q.isPending && (
          <tr>
            <td colSpan={4}>Loading from /api/products…</td>
          </tr>
        )}
        {q.data?.slice(0, 8).map((r) => (
          <tr key={r.sku}>
            <td>{r.sku}</td>
            <td>{r.name}</td>
            <td>${r.price.toFixed(2)}</td>
            <td>{r.stock}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export const Row = memo(function Row({ i }: { i: number }) {
  return (
    <div className="perf-row" style={{ height: 28 }}>
      <span>#{i}</span>
      <span>Order {10000 + i}</span>
      <span>${((i * 37) % 900) / 10 + 5}</span>
    </div>
  );
});
