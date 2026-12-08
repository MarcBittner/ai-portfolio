import { gate } from "./golden";

void (async () => {
  const shipped = await gate("none");
  console.log(`golden transcripts, shipped config: ${shipped.passed}/${shipped.total}`);
  for (const [name, c] of Object.entries(shipped.categories)) console.log(`  ${name.padEnd(24)} ${c.passed}/${c.total}`);
  for (const r of shipped.rows.filter((r) => r.failures.length)) console.log(`  FAIL ${r.id}: ${r.failures.join("; ")}`);
  let ok = shipped.ship;
  for (const change of ["upfront", "longplans", "evenings"]) {
    const g = await gate(change);
    console.log(`risky change "${change}": ${g.ship ? "NOT CAUGHT" : "blocked"} (${g.total - g.passed} failing)`);
    ok &&= !g.ship;
  }
  process.exit(ok ? 0 : 1);
})();
