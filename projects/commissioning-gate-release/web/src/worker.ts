import { certificateValues, compareValues } from "./plan";
import type { Data } from "./types";

self.onmessage = (e: MessageEvent<Data>) => self.postMessage({ compares: compareValues(e.data), certificates: certificateValues(e.data) });
