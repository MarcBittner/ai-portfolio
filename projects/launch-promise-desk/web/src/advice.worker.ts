import type { Board } from "./types";
import { advise } from "./view";

self.onmessage = (e: MessageEvent<Board>) => self.postMessage(advise(e.data));
