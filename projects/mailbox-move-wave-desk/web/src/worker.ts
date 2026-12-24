import { nightOptions } from "./core/night";
import { fewestWeekends, solve } from "./core/planner";
import { review } from "./core/rules";
import type { Answer, Job } from "./jobs";

const send = (a: Answer) => postMessage(a);

onmessage = (e: MessageEvent<Job>) => {
  const job = e.data;
  if (job.type === "plan") send({ type: "plan", solution: solve(job.estate, job.cfg, job.start) });
  else if (job.type === "night") send({ type: "night", result: nightOptions(job.estate, job.cfg, job.waves, job.failed) });
  else {
    const { estate, cfg } = job;
    const left = estate.mailboxes.filter((m) => m.kind === "User" && !(m.address in cfg.done)).length;
    const sizes = [...new Set([cfg.later - 10, cfg.later, cfg.later + 10, cfg.later + 20, left])].filter((n) => n > 0 && n <= left).sort((a, b) => a - b);
    let start = job.waves;
    sizes.forEach((later, i) => {
      const last = i === sizes.length - 1;
      // With everyone in one go there is no pilot either.
      const next = { ...cfg, later, pilot: later >= left ? left : cfg.pilot };
      next.weekends = later === cfg.later ? cfg.weekends : fewestWeekends(estate, next);
      // A plan from the file is planned again as well, or it would stand beside regrouped ones as if the size made the difference.
      let waves = later === cfg.later && job.regrouped ? job.waves : null;
      for (let tries = 0; !waves && tries < 3; tries++, next.weekends++) {
        waves = solve(estate, next, start).waves;
        if (waves) break;
      }
      if (waves) start = waves;
      const r = waves && review(estate, next, waves);
      send({ type: "size", last, row: { later, weekends: next.weekends, people: r?.people.length ?? 0, cost: r?.cost ?? 0, waves } });
    });
  }
};
