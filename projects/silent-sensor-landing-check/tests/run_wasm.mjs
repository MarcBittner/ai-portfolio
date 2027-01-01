// Runs all 96 landings with the committed browser files: node tests/run_wasm.mjs <wait ms>
import { readFileSync } from "node:fs";
import { fly } from "../src/silentsensor/static/sim.js";

const at = (path) => new URL(`../src/silentsensor/static/${path}`, import.meta.url);
const load = async (name) => (await WebAssembly.instantiate(readFileSync(at(`builds/${name}`)), {})).instance.exports;
const { cases } = JSON.parse(readFileSync(at("data/cases.json"), "utf8"));
const bench = await load("bench.wasm");
const flight = await load(`wait-${process.argv[2]}.wasm`);
console.log(JSON.stringify(cases.map((c) => fly(bench, flight, c))));
