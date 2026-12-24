import { serve } from "../engine/sandbox.ts";
import type { Request } from "../engine/types.ts";

const answer = serve((reply) => self.postMessage(reply), (name) => {
  throw new Error(`The package "${name}" is not available in this page`);
});
let last = Promise.resolve();
self.onmessage = ({ data }: MessageEvent<Request>) => {
  last = last.then(() => answer(data));
};
