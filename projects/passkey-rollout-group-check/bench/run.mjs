// Draws every prepared release 20 times and files what each of the two ways answered.
// It never reads the right answers.
import fs from "node:fs";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { judge } from "../src/rolloutcheck/static/check.mjs";
import { draw } from "./draw.mjs";
import { usual } from "./usual.mjs";

const DRAWS = 20;
const record = { today: "2026-12-31", owner: "Priya", stand_in: "Tomas", releases: [] };
const choice = { worst_fall_points: 10, stand_in_days: 90, look_again_days: 14 };

function answers(release, number) {
  return Array.from({ length: DRAWS }, (_, k) => {
    const week = draw(release, number * 1000 + k);
    const r = judge({ ...week, record, choice, next: "all" });
    const u = usual(week.events);
    return {
      check: r.verdict, usual: u.verdict, usual_total: u.total, one_day: u.enough_after_one_day,
      groups: r.groups.map((g) => [g.shops, g.old, g.new, g.word]),
    };
  });
}

if (isMainThread) {
  const releases = JSON.parse(fs.readFileSync(new URL("releases.json", import.meta.url)));
  const ids = Object.keys(releases);
  const parts = await Promise.all([0, 1].map((part) => new Promise((resolve, reject) => {
    const w = new Worker(new URL(import.meta.url), { workerData: ids.filter((_, i) => i % 2 === part).map((id) => [id, releases[id]]) });
    w.on("message", resolve).on("error", reject);
  })));
  const all = Object.assign({}, ...parts);
  const lines = ids.map((id) => `"${id}":${JSON.stringify(all[id])}`);
  fs.writeFileSync(new URL("../src/rolloutcheck/static/runs/answers.json", import.meta.url), `{\n${lines.join(",\n")}\n}\n`);
} else {
  parentPort.postMessage(Object.fromEntries(workerData.map(([id, release]) => [id, answers(release, Number(id.slice(1)))])));
}
