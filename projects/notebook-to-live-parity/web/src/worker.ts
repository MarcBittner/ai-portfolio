// The engine runs here, so a long replay never freezes the page.
type Exports = {
  memory: WebAssembly.Memory;
  reserve(len: number): number;
  call(ptr: number, len: number): number;
  release(ptr: number): void;
};

let engine: Promise<Exports> | null = null;

async function start(): Promise<Exports> {
  const r = await fetch("/parity_engine.wasm").catch(() => null);
  if (!r?.ok) throw new Error("The engine file did not load");
  const { instance } = await WebAssembly.instantiate(await r.arrayBuffer());
  return instance.exports as unknown as Exports;
}

async function ask(request: unknown): Promise<unknown> {
  engine ??= start();
  const e = await engine.catch((why) => {
    engine = null;
    throw why;
  });
  const bytes = new TextEncoder().encode(JSON.stringify(request));
  const at = e.reserve(bytes.length);
  new Uint8Array(e.memory.buffer, at, bytes.length).set(bytes);
  const out = e.call(at, bytes.length);
  const length = new DataView(e.memory.buffer).getUint32(out, true);
  const text = new TextDecoder().decode(new Uint8Array(e.memory.buffer, out + 4, length));
  e.release(out);
  return JSON.parse(text);
}

// One request at a time, in the order they came.
let queue: Promise<unknown> = Promise.resolve();
self.onmessage = (m: MessageEvent<{ id: number; request: unknown }>) => {
  queue = queue.then(() =>
    ask(m.data.request).then(
      (answer) => self.postMessage({ id: m.data.id, answer }),
      (e) => {
        const broken = !(e instanceof Error) || e instanceof WebAssembly.RuntimeError;
        // An engine that stopped halfway cannot be trusted with the next request.
        if (broken) engine = null;
        self.postMessage({ id: m.data.id, answer: { error: broken ? "The engine stopped on this data. Reset the sample data to go on" : e.message } });
      },
    ),
  );
};
