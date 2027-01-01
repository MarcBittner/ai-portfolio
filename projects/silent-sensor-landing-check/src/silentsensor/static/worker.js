// Runs in the background of the page: checks the file, then flies the shown landing and all the others with it.
import { fly, judge } from "./sim.js";
import { browserCheck, checkFile, fromBase64 } from "./verify.js";

const get = async (path, kind) => {
  const response = await fetch(`./${path}`, { cache: "no-cache" });
  if (!response.ok) throw new Error(`could not load ${path}`);
  return response[kind]();
};

async function serverCheck(listText, signature) {
  const response = await fetch("/api/check-signature", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ list_text: listText, signature }),
  });
  if (!response.ok) throw new Error("the signature could not be checked");
  return (await response.json()).valid;
}

async function run({ build }) {
  const [listText, signatureText, keyText, data, setup] = await Promise.all([
    get("builds/release.json", "text"), get("builds/release.sig", "text"), get("builds/public-key.txt", "text"),
    get("data/cases.json", "json"), get("data/setup.json", "json"),
  ]);
  const signature = fromBase64(signatureText);
  const publicKey = fromBase64(keyText);
  let onServer = false;
  const check = async (key, sig, bytes) => {
    const here = await browserCheck(key, sig, bytes);
    if (here !== null) return here;
    onServer = true;
    return serverCheck(listText, signatureText.trim());
  };

  const start = async (name, file) => {
    const bytes = await get(`builds/${file}`, "arrayBuffer");
    const verdict = await checkFile({ file: name, bytes, listText, signature, publicKey, check });
    // The bytes that were checked are the bytes that start.
    const module = verdict.refused ? null : (await WebAssembly.instantiate(bytes, {})).instance.exports;
    return { ...verdict, module };
  };

  const changed = build === "changed";
  const name = `wait-${changed ? "200" : build}.wasm`;
  const flight = await start(name, changed ? "wait-200-changed.wasm" : name);
  const bench = await start("bench.wasm", "bench.wasm");
  const refused = flight.refused || bench.refused;
  const out = { build, onServer, refused, fingerprint: flight.fingerprint, signed: flight.signed };
  if (refused) {
    if (changed) out.changedLine = await get("builds/changed-line.json", "json");
    return out;
  }
  out.shown = fly(bench.module, flight.module, data.cases[data.shown], true);
  const results = data.cases.map((c) => fly(bench.module, flight.module, c));
  out.counts = judge(data.cases, results, setup);
  const name_ = (i) => (i < 0 ? null : { ...data.cases[i], result: results[i] });
  out.firstHard = name_(out.counts.firstHard);
  out.firstBroken = name_(out.counts.firstBroken);
  out.shownCase = data.cases[data.shown];
  out.rule = setup.judge;
  out.slowAt = setup.limits.slow_at_mm.value;
  return out;
}

onmessage = async ({ data }) => {
  try {
    postMessage({ ok: true, result: await run(data), id: data.id });
  } catch (error) {
    postMessage({ ok: false, message: String(error.message || error), id: data.id });
  }
};
