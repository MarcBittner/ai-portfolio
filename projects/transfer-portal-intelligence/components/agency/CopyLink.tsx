"use client";
import { useState } from "react";

export function CopyLink({ path }: { path: string }) {
  const [said, setSaid] = useState("");
  return (
    <span className="flex flex-wrap items-center gap-2">
      <button type="button" className="btn" onClick={async () => {
        const url = window.location.origin + path;
        try { await navigator.clipboard.writeText(url); setSaid("Link copied."); }
        catch { setSaid(`Copy this: ${url}`); }
      }}>Copy the link</button>
      <span aria-live="polite" className="muted break-all">{said}</span>
    </span>
  );
}
