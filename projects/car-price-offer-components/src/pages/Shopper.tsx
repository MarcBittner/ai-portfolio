import { useQuery } from "@apollo/client";
import { MARKET } from "../client/queries";
import { toggleSaved, useAppDispatch, useAppSelector } from "../client/store";
import { OfferCard } from "../components/OfferCard";
import { Pickers } from "../components/Pickers";
import { PriceCurve } from "../components/PriceCurve";
import { ErrorNotice, Loading } from "../components/States";
import { money, type Market } from "../shared/types";
import { useCatalog } from "./useCatalog";

export function Shopper() {
  const catalog = useCatalog();
  const { vehicleId, areaId, programId, saved } = useAppSelector((s) => s.selection);
  const dispatch = useAppDispatch();
  const { data, previousData, loading, error, refetch } = useQuery<{ market: Market }>(MARKET, { variables: { vehicleId, areaId, programId } });
  const market = (data ?? previousData)?.market;
  const best = market?.offers[0];
  return (
    <section>
      <h1>Is this a good price near you?</h1>
      <p className="lead">Dealer offers set against MSRP and what local buyers paid.</p>
      {catalog.data && <Pickers vehicles={catalog.data.vehicles} areas={catalog.data.areas} programs={catalog.data.programs} />}
      {error && <ErrorNotice message={`Prices did not load: ${error.message}`} onRetry={() => void refetch()} />}
      {loading && <Loading label="local prices" />}
      {market && best && !error && (
        <div aria-busy={loading} style={{ ["--brand" as string]: market.program.color }}>
          {market.program.memberSaving > 0 && <p className="program">{`${market.program.name} members save ${money(market.program.memberSaving)} on each offer below.`}</p>}
          <div className="card">
            <h2>{market.vehicle.name} in {market.area.name}</h2>
            <p>{market.sales} local sales. Median price paid <strong>{money(market.median)}</strong>.</p>
            <PriceCurve bins={market.bins} sales={market.sales} markers={[
              { label: "Best offer", price: best.memberPrice, color: "var(--brand)" },
              { label: "Median paid", price: market.median, color: "#475569" },
              { label: "MSRP", price: market.vehicle.msrp, color: "#d97706" },
            ]} />
          </div>
          <div className="grid">
            {market.offers.map((o) => {
              const key = `${vehicleId}:${areaId}:${o.id}`;
              return <OfferCard key={key} offer={o} saved={saved.includes(key)} onSave={() => dispatch(toggleSaved(key))} />;
            })}
          </div>
          <p className="muted">Saved offers: {saved.length}</p>
        </div>
      )}
    </section>
  );
}
