importScripts("wasm_exec.js");
const ready = (async () => {
  const go = new Go();
  const response = await fetch("checker.wasm");
  if (!response.ok) throw new Error("the checker could not be loaded");
  const { instance } = await WebAssembly.instantiate(await response.arrayBuffer(), go.importObject);
  go.run(instance);
})();
ready.then(() => postMessage({ ready: true }), (e) => postMessage({ failed: String(e.message || e) }));
onmessage = async ({ data }) => {
  try { await ready; } catch { return; } // the page was already told
  postMessage({ id: data.id, result: JSON.parse(self.graderAudit(JSON.stringify(data.task))) });
};
