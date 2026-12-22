"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

export default function CorrectionDesk({ slug, notes }: { slug: string; notes: string[] }) {
  const router = useRouter();
  const [note, setNote] = useState(0);
  const [status, setStatus] = useState("");
  const [pending, startTransition] = useTransition();

  async function publish() {
    setStatus("Publishing…");
    const res = await fetch("/api/corrections", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ slug, note }),
    });
    if (!res.ok) {
      setStatus("The correction could not be published.");
      return;
    }
    setStatus("Published. Every edition carrying this story has been rebuilt.");
    startTransition(() => router.refresh());
  }

  return (
    <section className="panel" aria-labelledby="desk">
      <h2 id="desk">Editor&apos;s desk</h2>
      <p>
        <label htmlFor="note">Correction to publish</label>
        <br />
        <select id="note" value={note} onChange={(e) => setNote(Number(e.target.value))}>
          {notes.map((n, i) => (
            <option key={n} value={i}>
              {n}
            </option>
          ))}
        </select>
      </p>
      <button type="button" onClick={publish} disabled={pending}>
        Publish correction
      </button>
      <p role="status">{status}</p>
    </section>
  );
}
