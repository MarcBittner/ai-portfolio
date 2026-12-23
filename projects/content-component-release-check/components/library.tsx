// The shared component library. Marketing, portal and checkout all render these.
type Props = Record<string, string>;

export function Hero({ heading, body, imageAlt, ctaLabel }: Props) {
  return (
    <section className="c-hero">
      <div className="c-art" role="img" aria-label={imageAlt || undefined} />
      <h3>{heading}</h3>
      {body && <p>{body}</p>}
      <span className="c-cta">{ctaLabel}</span>
    </section>
  );
}

export function PlanCard({ planName, price, monthlyPrice, summary, badge, footnote }: Props) {
  return (
    <article className="c-plan">
      {badge && <span className="c-badge">{badge}</span>}
      <h3>{planName}</h3>
      <p className="c-price">{monthlyPrice ?? price ?? <em>No price shown</em>}</p>
      {summary && <p>{summary}</p>}
      {footnote !== undefined && <small>{footnote || "Taxes not included."}</small>}
    </article>
  );
}

export function Notice({ message, tone }: Props) {
  return <p className={`c-notice tone-${tone ?? "none"}`}>{message}</p>;
}

export const library: Record<string, (p: Props) => React.ReactNode> = { Hero, PlanCard, Notice };
