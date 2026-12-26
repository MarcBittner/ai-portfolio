import { advise } from "./advice";
import type { Program } from "./types";

self.onmessage = (e: MessageEvent<Program>) => self.postMessage(advise(e.data));
