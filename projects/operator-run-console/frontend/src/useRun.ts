import { useCallback, useEffect, useRef, useState } from "react";
import type { RunEvent } from "./types";

export type Status = "idle" | "running" | "awaiting" | "done" | "error";

export function useRun() {
  const ws = useRef<WebSocket | null>(null);
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [status, setStatus] = useState<Status>("idle");

  useEffect(() => () => ws.current?.close(), []);

  const start = useCallback((caseId: string) => {
    ws.current?.close();
    setEvents([]);
    setStatus("running");
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const sock = new WebSocket(`${proto}://${location.host}/ws/run`);
    ws.current = sock;
    sock.onopen = () => sock.send(JSON.stringify({ case_id: caseId }));
    sock.onmessage = (m) => {
      const ev: RunEvent = JSON.parse(m.data);
      setEvents((prev) => [...prev, ev]);
      if (ev.type === "approval_required") setStatus("awaiting");
      else if (ev.type === "approval") setStatus("running");
      else if (ev.type === "done") setStatus("done");
      else if (ev.type === "error") setStatus("error");
    };
    sock.onerror = () => setStatus("error");
  }, []);

  const decide = useCallback((decision: "approve" | "reject") => {
    ws.current?.send(JSON.stringify({ decision }));
    setStatus("running");
  }, []);

  return { events, status, start, decide };
}
