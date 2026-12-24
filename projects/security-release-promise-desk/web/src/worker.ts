import { advise, type Allowed } from "./model/advise";
import type { Plan } from "./model/types";

self.onmessage = (e: MessageEvent<{ plan: Plan; allowed: Allowed }>) => {
  const { options, tried, everyPair } = advise(e.data.plan, e.data.allowed);
  self.postMessage({ sets: options.map((o) => ({ name: o.name, changes: o.changes })), tried, everyPair });
};
