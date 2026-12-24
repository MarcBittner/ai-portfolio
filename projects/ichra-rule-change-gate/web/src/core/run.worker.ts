import { execute, type Input } from "./execute";

const send = self.postMessage.bind(self);
self.onmessage = (e: MessageEvent<Input>) => send({ done: execute(e.data) });
send({ ready: true });
