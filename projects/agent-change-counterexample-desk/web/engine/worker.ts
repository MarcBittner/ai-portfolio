import { startPhp, type Job } from "./php";

declare const WASM_FILE: string;
declare const WASM_SIZE: number;
declare const PHP_FILES: string;

async function download(): Promise<ArrayBuffer> {
  const response = await fetch(WASM_FILE);
  if (!response.ok || !response.body) throw new Error(`${WASM_FILE} answered ${response.status}`);
  const bytes = new Uint8Array(WASM_SIZE);
  let got = 0;
  let told = 0;
  for (const reader = response.body.getReader(); ;) {
    const { done, value } = await reader.read();
    if (done) break;
    bytes.set(value, got);
    got += value.length;
    const percent = Math.floor((got / WASM_SIZE) * 100);
    if (percent > told) postMessage({ loading: (told = percent) });
  }
  if (got !== WASM_SIZE) throw new Error("PHP was only partly downloaded");
  return bytes.buffer;
}

const started = (async () => {
  const [wasm, files] = await Promise.all([
    download().then((b) => WebAssembly.compile(b)),
    fetch(PHP_FILES).then((r) => r.json() as Promise<Record<string, string>>),
  ]);
  return startPhp(wasm, files);
})();
started.then(() => postMessage({ ready: true }), (e: Error) => postMessage({ failed: e.message }));

self.onmessage = async ({ data }: MessageEvent<{ id: number; job: Job }>) => {
  try {
    postMessage({ id: data.id, result: await (await started)(data.job) });
  } catch (e) {
    postMessage({ id: data.id, crashed: e instanceof Error ? e.message : String(e) });
  }
};
