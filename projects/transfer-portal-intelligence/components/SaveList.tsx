"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";

export function SaveList({ filters }: { filters: Record<string, unknown> }) {
  const router = useRouter();
  const [name, setName] = useState("");
  const [msg, setMsg] = useState("");
  return (
    <div className="row">
      <label>Save these filters as a smart list
        <input value={name} maxLength={60} onChange={(e) => setName(e.target.value)} placeholder="List name" />
      </label>
      <button type="button" onClick={async () => {
        const r = await fetch("/api/lists", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ action: "create", name, filters }) });
        if (r.ok) router.push("/lists");
        else setMsg((await r.json()).error);
      }}>Save list</button>
      {msg ? <span className="err">{msg}</span> : null}
    </div>
  );
}
