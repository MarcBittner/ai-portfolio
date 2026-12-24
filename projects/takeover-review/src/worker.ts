import { answer } from "./answer.ts";
import type { Job } from "./core/types.ts";

self.onmessage = (event: MessageEvent<Job>) => void answer(event.data, (message) => self.postMessage(message));
