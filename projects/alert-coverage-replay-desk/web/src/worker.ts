import { advise } from "./advise";
import type { Desk, Log } from "./model";

export interface Job { id: number; desk: Desk; log: Log; seen: Log }

onmessage = (e: MessageEvent<Job>) => {
  const { id, desk, log, seen } = e.data;
  postMessage({ id, advice: advise(desk, log, seen) });
};
