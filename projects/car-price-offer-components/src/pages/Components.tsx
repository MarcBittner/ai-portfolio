import { OfferCard } from "../components/OfferCard";
import { PriceCurve } from "../components/PriceCurve";
import { RatingBadge } from "../components/RatingBadge";
import { ErrorNotice, Loading } from "../components/States";
import type { Offer } from "../shared/types";

const offer: Offer = { id: "x", dealer: "Example Motors", miles: 7, price: 29500, memberPrice: 29000, rating: "GREAT", underMsrp: 1000, published: false };
const bins = [3, 9, 16, 11, 5].map((count, i) => ({ from: 28000 + i * 1000, to: 29000 + i * 1000, count }));

export function Components() {
  const examples: [string, string, JSX.Element][] = [
    ["RatingBadge", "rating: GREAT | FAIR | ABOVE", <div className="row"><RatingBadge rating="GREAT" /><RatingBadge rating="FAIR" /><RatingBadge rating="ABOVE" /></div>],
    ["OfferCard, member price", "offer, saved?, onSave?", <OfferCard offer={offer} onSave={() => undefined} />],
    ["OfferCard, over MSRP, read only", "no onSave, so no button", <OfferCard offer={{ ...offer, price: 31200, memberPrice: 31200, rating: "ABOVE", underMsrp: -700 }} />],
    ["PriceCurve", "bins, sales, markers[]", <PriceCurve bins={bins} sales={44} markers={[{ label: "Offer", price: 29500, color: "#1d4ed8" }]} />],
    ["PriceCurve, no data", "sales: 0", <PriceCurve bins={[]} sales={0} markers={[]} />],
    ["Loading", "label", <Loading label="local prices" />],
    ["ErrorNotice", "message, onRetry?", <ErrorNotice message="Prices did not load." onRetry={() => undefined} />],
  ];
  return (
    <section>
      <h1>Shared components</h1>
      <p className="lead">The shopper page and the dealer desk are built from these. Each is shown with fixed props.</p>
      <div className="grid">
        {examples.map(([name, props, element]) => (
          <div className="example" key={name}>
            <h2>{name}</h2>
            <code>{props}</code>
            {element}
          </div>
        ))}
      </div>
    </section>
  );
}
