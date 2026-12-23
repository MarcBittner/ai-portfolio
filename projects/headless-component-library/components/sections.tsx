import type { Kind } from "../lib/model";

type Props = Record<string, string>;

function Hero({ heading, body, imageSrc, imageAlt }: Props) {
  return (
    <div className="hero">
      <div>
        <h2>{heading}</h2>
        <p>{body}</p>
      </div>
      {imageSrc ? <img src={imageSrc} alt={imageAlt} width={320} height={200} /> : <div className="hero__noimage">No image</div>}
    </div>
  );
}

function FeatureGrid({ heading, items }: Props) {
  return (
    <div className="features">
      <h3>{heading}</h3>
      <ul>
        {items.split("\n").filter(Boolean).map((line, i) => {
          const [title, ...detail] = line.split(":");
          return (
            <li key={i}>
              <strong>{title}</strong>
              <span>{detail.join(":").trim()}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Quote({ quote, author }: Props) {
  return (
    <figure className="quote">
      <blockquote>{quote}</blockquote>
      <figcaption>{author}</figcaption>
    </figure>
  );
}

function CallToAction({ heading, buttonLabel, href }: Props) {
  return (
    <div className="cta">
      <h3>{heading}</h3>
      <a href={href} onClick={(e) => e.preventDefault()}>{buttonLabel}</a>
    </div>
  );
}

export const components: Record<Kind, (props: Props) => React.JSX.Element> = {
  hero: Hero,
  featureGrid: FeatureGrid,
  quote: Quote,
  callToAction: CallToAction,
};
