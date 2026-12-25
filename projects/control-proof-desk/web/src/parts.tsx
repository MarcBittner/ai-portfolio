import { useState, type ReactNode } from "react";
import type { Tone } from "./desk";
import type { Texts } from "./records";

export const dateValue = (t: number) => new Date(t).toISOString().slice(0, 10);
export function Tag({ tone, children }: { tone: Tone; children: ReactNode }) { return <span className={`tag ${tone}`}>{children}</span>; }

export function CopyButton({ text, label }: { text: string; label: string }) {
  const [said, setSaid] = useState("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setSaid("Copied"); } catch { setSaid("This browser does not allow copying. Select the text instead."); }
    setTimeout(() => setSaid(""), 3000);
  };
  return <><button onClick={copy}>{label}</button><span className="said" role="status">{said}</span></>;
}

export async function sha256(texts: Texts): Promise<Record<string, string>> {
  const out: Record<string, string> = {};
  for (const [name, text] of Object.entries(texts)) {
    // Browsers offer this only on https and localhost.
    out[name] = globalThis.crypto?.subtle
      ? [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)))].map((b) => b.toString(16).padStart(2, "0")).join("")
      : "not available without https";
  }
  return out;
}
