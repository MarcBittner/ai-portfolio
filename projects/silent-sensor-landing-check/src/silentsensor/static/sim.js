// One landing: the bench makes the frames, the flight software answers with one command. The same code runs in
// the page's worker and in the tests.
export const KINDS = ["silent", "returns", "frozen", "late", "good"];
const ON_GROUND = 4;
const HOLDING = 2;
const SLOW_LANDING = 3;

export function fly(bench, flight, c, keepTrack = false) {
  bench.bench_init(KINDS.indexOf(c.kind), c.fault_height_mm, c.fault_ms, c.load_g, c.gust_seed, c.line_seed);
  flight.fsw_reset();
  const track = keepTrack ? [[0, bench.bench_height_mm()]] : null;
  let command = flight.fsw_step(0);
  for (let now = 10; now <= 120000 && flight.fsw_state() !== ON_GROUND; now += 10) {
    const frames = bench.bench_step(now, command);
    for (let i = 0; i < frames; i++) {
      flight.fsw_rx(now, bench.bench_frame(i, 0), bench.bench_frame(i, 1), bench.bench_frame(i, 2));
    }
    command = flight.fsw_step(now);
    if (track && (now % 50 === 0 || now === bench.bench_touch_ms())) track.push([now, bench.bench_height_mm()]);
  }
  const log = [];
  for (let i = 0; i < flight.fsw_log_count(); i++) log.push([0, 1, 2, 3, 4].map((f) => flight.fsw_log(i, f)));
  const fault = bench.bench_fault_ms();
  const before = log.filter((e) => fault >= 0 && e[0] < fault).at(-1);
  const result = {
    touchdown_mm_s: bench.bench_touch_speed(),
    touchdown_ms: bench.bench_touch_ms(),
    fault_ms: fault,
    broke_off: log.some((e) => e[2] === HOLDING),
    noticed:
      log.some((e) => fault >= 0 && e[0] >= fault && e[2] === HOLDING) ||
      (before !== undefined && (before[2] === HOLDING || before[2] === SLOW_LANDING)),
    log: log.map((e) => e.slice(0, 4)),
  };
  if (keepTrack) Object.assign(result, { track, values: log.map((e) => e[4]) });
  return result;
}

// The rule for "ready", written down before the first run, applied to the results of all landings.
export function judge(cases, results, setup) {
  const rule = setup.judge;
  const hard = results.map((r) => r.touchdown_mm_s < 0 || r.touchdown_mm_s > rule.hard_mm_s.value);
  const count = (test) => cases.filter((c, i) => test(c, i)).length;
  const kinds = Object.fromEntries(
    KINDS.map((kind) => [
      kind,
      {
        total: count((c) => c.kind === kind),
        hard: count((c, i) => c.kind === kind && hard[i]),
        unnoticed: count((c, i) => c.kind === kind && results[i].fault_ms >= 0 && !results[i].noticed),
      },
    ]),
  );
  const out = {
    total: cases.length,
    faulted: count((c) => c.kind !== "good"),
    good: count((c) => c.kind === "good"),
    hardFaulted: count((c, i) => c.kind !== "good" && hard[i]),
    hardGood: count((c, i) => c.kind === "good" && hard[i]),
    broken: count((c, i) => c.kind === "good" && results[i].broke_off),
    firstHard: hard.indexOf(true),
    firstBroken: cases.findIndex((c, i) => c.kind === "good" && results[i].broke_off),
    kinds,
  };
  out.ready = out.hardFaulted + out.hardGood <= rule.hard_allowed.value && out.broken <= rule.broken_allowed.value;
  return out;
}
