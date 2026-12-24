import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { PARTNERS } from "../shared/partners";
import { ownSession } from "./api";
import { App } from "./App";
import { SignPage } from "./Sign";
import "./style.css";

const query = new URLSearchParams(location.search);
const known = (id: string | null) => (id && Object.hasOwn(PARTNERS, id) ? id : "harbor");

function Root() {
  const [partner, setPartner] = useState(() => known(query.get("partner") ?? query.get("p")));
  useEffect(() => {
    document.documentElement.dataset.partner = partner;
  }, [partner]);
  const [sid] = useState(() => query.get("s") ?? ownSession());
  if (location.pathname === "/sign") return <SignPage where={{ sid, partner }} taskId={query.get("t") ?? ""} />;
  const choose = (id: string) => {
    history.replaceState(null, "", `?partner=${id}`);
    setPartner(id);
  };
  return <App key={partner} sid={sid} partnerId={partner} onPartner={choose} />;
}

createRoot(document.getElementById("root")!).render(<StrictMode><Root /></StrictMode>);
