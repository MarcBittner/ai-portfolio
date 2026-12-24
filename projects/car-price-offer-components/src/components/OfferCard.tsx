import type { Offer } from "../shared/types";
import { money } from "../shared/types";
import { RatingBadge } from "./RatingBadge";

export function OfferCard({ offer, saved, onSave }: { offer: Offer; saved?: boolean; onSave?: () => void }) {
  const member = offer.memberPrice !== offer.price;
  return (
    <article className="card offer" aria-label={`Offer from ${offer.dealer}`}>
      <header><h3>{offer.dealer}</h3><RatingBadge rating={offer.rating} /></header>
      <p className="price">{money(offer.memberPrice)}</p>
      {member && <p className="muted">Member price. Public price <s>{money(offer.price)}</s></p>}
      <p>{offer.underMsrp >= 0 ? `${money(offer.underMsrp)} under MSRP` : `${money(-offer.underMsrp)} over MSRP`}</p>
      <p className="muted">{offer.miles} miles away{offer.published ? " · updated by you" : ""}</p>
      {onSave && <button onClick={onSave} aria-pressed={saved}>{saved ? "Saved" : "Save offer"}</button>}
    </article>
  );
}
