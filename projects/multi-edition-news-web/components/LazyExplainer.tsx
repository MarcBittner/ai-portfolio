"use client";

import dynamic from "next/dynamic";
import { useState } from "react";

const Explainer = dynamic(() => import("./Explainer"), { loading: () => <p>Loading the player…</p> });

export default function LazyExplainer() {
  const [open, setOpen] = useState(false);
  if (open) return <Explainer />;
  return (
    <p>
      <button type="button" onClick={() => setOpen(true)}>
        Play the animated explainer
      </button>{" "}
      <span className="meta">The player code is downloaded only when asked for.</span>
    </p>
  );
}
