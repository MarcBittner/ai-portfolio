import "@fontsource/source-serif-4/latin-400.css";
import "@fontsource/source-serif-4/latin-600.css";
import "@fontsource/public-sans/latin-400.css";
import "@fontsource/public-sans/latin-600.css";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { type Atlas, decode, type Model } from "./atlas";
import "./style.css";

function Load() {
  const [model, setModel] = useState<Model | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    setFailed(false);
    fetch("/atlas.json")
      .then((reply) => (reply.ok ? (reply.json() as Promise<Atlas>) : Promise.reject(new Error(String(reply.status)))))
      .then((atlas) => setModel(decode(atlas)), () => setFailed(true));
  }, [attempt]);
  if (model) return <App model={model} />;
  return (
    <main className="waiting">
      <h1>Most US counties are past their peak. Most Americans don’t live there.</h1>
      {failed ? (
        <p role="alert">The county counts did not arrive. <button onClick={() => setAttempt(attempt + 1)}>Try again</button></p>
      ) : (
        <p role="status">Loading the county counts…</p>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><Load /></StrictMode>);
