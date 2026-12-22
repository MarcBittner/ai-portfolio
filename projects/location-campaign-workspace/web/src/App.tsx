import { useCallback, useEffect, useState } from "react";
import type { Audience } from "../../src/shared/types.js";
import { api } from "./api.js";
import { AskBox } from "./AskBox.js";
import { AudienceStep } from "./AudienceStep.js";
import { CampaignStep } from "./CampaignStep.js";
import { PlacesStep } from "./PlacesStep.js";

export function App() {
  const [audiences, setAudiences] = useState<Audience[]>([]);
  const [error, setError] = useState("");
  const reload = useCallback(() => api<Audience[]>("/api/audiences").then(setAudiences, (e: Error) => setError(e.message)), []);
  useEffect(() => void reload(), [reload]);

  return (
    <>
      <header>
        <h1>Location campaign workspace</h1>
        <p>
          Did the campaign bring people into the stores? Places, audiences, campaigns and visit measurement share one place list and one definition of a
          visit, instead of four tools that disagree.
        </p>
        <nav aria-label="Steps">
          <a href="#places">1. Places and foot traffic</a>
          <a href="#audience">2. Audience</a>
          <a href="#campaign">3. Campaign and visit lift</a>
          <a href="#ask">Ask a question</a>
        </nav>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      <main>
        <PlacesStep />
        <AudienceStep onSaved={reload} />
        <CampaignStep audiences={audiences} />
        <AskBox />
      </main>
      <footer>Burger chains, stores, devices and campaign response are all invented.</footer>
    </>
  );
}
