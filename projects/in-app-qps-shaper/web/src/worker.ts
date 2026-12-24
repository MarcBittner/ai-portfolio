interface Scope {
  location: Location; postMessage(m: unknown): void; onmessage: ((e: MessageEvent<{ id: number; op: string; input: string }>) => void) | null;
  Go: new () => { importObject: WebAssembly.Imports; run(i: WebAssembly.Instance): Promise<void> }; deskCall(op: string, input: string): string;
}
const scope = self as unknown as Scope;

const ready = (async () => {
  const base = scope.location.origin;
  await import(/* @vite-ignore */ `${base}/wasm_exec.js`);
  const go = new scope.Go();
  const res = await fetch(`${base}/core.wasm`);
  if (!res.ok) throw new Error(`core.wasm answers ${res.status}`);
  const { instance } = await WebAssembly.instantiateStreaming(res, go.importObject);
  void go.run(instance);
})();

scope.onmessage = async (e) => {
  const { id, op, input } = e.data;
  try {
    await ready;
    const from = performance.now();
    const answer = scope.deskCall(op, input);
    scope.postMessage({ id, answer, ms: performance.now() - from });
  } catch {
    scope.postMessage({ id, answer: JSON.stringify({ error: "The shaper could not be loaded. Reload the page to try again." }), ms: 0 });
  }
};
