import { useMutation, useQuery } from "@apollo/client";
import { useState } from "react";
import { MARKET, PUBLISH } from "../client/queries";
import { useAppSelector } from "../client/store";
import { OfferCard } from "../components/OfferCard";
import { Pickers } from "../components/Pickers";
import { PriceCurve } from "../components/PriceCurve";
import { ErrorNotice, Loading } from "../components/States";
import { money, type Market } from "../shared/types";
import { useCatalog } from "./useCatalog";

export function Dealer() {
  const catalog = useCatalog();
  const { vehicleId, areaId } = useAppSelector((s) => s.selection);
  const [dealerId, setDealerId] = useState("junction");
  const [draft, setDraft] = useState("");
  const [sent, setSent] = useState("");
  const variables = { vehicleId, areaId, programId: "public" };
  const { data, loading } = useQuery<{ market: Market }>(MARKET, { variables });
  const [publish, result] = useMutation(PUBLISH, { onError: () => undefined });
  const market = data?.market;
  const offer = market?.offers.find((o) => o.id === dealerId);
  const scope = `${vehicleId}:${areaId}:${dealerId}`;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSent("");
    const reply = await publish({
      variables: { vehicleId, areaId, dealerId, price: Math.round(Number(draft)) },
      update: (cache) => { cache.evict({ id: "ROOT_QUERY", fieldName: "market" }); cache.gc(); },
    });
    if (reply.data) setSent(scope);
  }

  return (
    <section>
      <h1>Dealer offer desk</h1>
      <p className="lead">Price one offer and see it as the shopper will, before and after you publish.</p>
      {catalog.data && <Pickers vehicles={catalog.data.vehicles} areas={catalog.data.areas} />}
      {loading && <Loading label="your offer" />}
      {market && offer && (
        <div className="split">
          <form className="card" onSubmit={submit}>
            <label>Dealership
              <select value={dealerId} onChange={(e) => { setDealerId(e.target.value); setDraft(""); setSent(""); result.reset(); }}>
                {catalog.data?.dealers.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </label>
            <label>New offer price (USD)
              <input type="number" inputMode="numeric" required min={1} step={1} value={draft} placeholder={String(offer.price)} onChange={(e) => setDraft(e.target.value)} />
            </label>
            <p className="muted">MSRP {money(market.vehicle.msrp)}. Median paid {money(market.median)}.</p>
            <button type="submit" disabled={result.loading}>Publish offer</button>
            {result.error && <ErrorNotice message={result.error.message} />}
            {sent === scope && <p className="ok" role="status">Published. The shopper page now shows it.</p>}
          </form>
          <div>
            <OfferCard offer={offer} />
            <div className="card">
              <PriceCurve bins={market.bins} sales={market.sales} markers={[
                { label: "Your offer", price: offer.price, color: "#1d4ed8" },
                { label: "Median paid", price: market.median, color: "#475569" },
              ]} />
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
