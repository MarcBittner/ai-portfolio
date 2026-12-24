import { useApolloClient } from "@apollo/client";
import { useState } from "react";
import { MARKET } from "../client/queries";
import { raceTwoAreas, useAppDispatch, useAppSelector, type Lane } from "../client/store";
import { ErrorNotice } from "../components/States";
import { money, type Market } from "../shared/types";

const names: Record<string, string> = { coast: "Coastal metro", mountain: "Mountain region" };

function LaneView({ title, lane }: { title: string; lane: Lane }) {
  const wrong = lane.shown && lane.shown.areaId !== lane.wanted;
  return (
    <article className="card" aria-label={title}>
      <h2>{title}</h2>
      {lane.shown ? (
        <>
          <p>Shopper picked <strong>{names[lane.wanted]}</strong></p>
          <p className="price">{money(lane.shown.median)}</p>
          <p className={wrong ? "error" : "ok"}>{wrong ? `Wrong: this is the median for ${names[lane.shown.areaId]}` : `Correct: median for ${names[lane.shown.areaId]}`}</p>
        </>
      ) : <p className="muted">Not run yet.</p>}
      <ol>{lane.log.map((line, i) => <li key={i}>{line}</li>)}</ol>
    </article>
  );
}

export function DefectLab() {
  const client = useApolloClient();
  const dispatch = useAppDispatch();
  const lab = useAppSelector((s) => s.lab);
  const vehicleId = useAppSelector((s) => s.selection.vehicleId);
  const [state, setState] = useState<"idle" | "running" | "failed">("idle");

  async function run() {
    setState("running");
    try {
      await raceTwoAreas(dispatch, async (areaId, delayMs) => {
        const { data } = await client.query<{ market: Market }>({
          query: MARKET, variables: { vehicleId, areaId, programId: "public", delayMs }, fetchPolicy: "no-cache",
        });
        return data.market.median;
      });
      setState("idle");
    } catch {
      setState("failed");
    }
  }

  return (
    <section>
      <h1>Defect replay: the late reply that shows the wrong price</h1>
      <p className="lead">A shopper picks Mountain region, then Coastal metro. The first request is slow and lands last. One reducer takes whatever arrives. The other checks which area is still wanted.</p>
      <button onClick={() => void run()} disabled={state === "running"}>{state === "running" ? "Running…" : "Run the two requests"}</button>
      {state === "failed" && <ErrorNotice message="A request failed, so the replay stopped." onRetry={() => void run()} />}
      <div className="split">
        <LaneView title="Before the fix" lane={lab.naive} />
        <LaneView title="After the fix" lane={lab.guarded} />
      </div>
    </section>
  );
}
