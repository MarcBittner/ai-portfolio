import { report, total } from "./eval";

report().then((r) => {
  for (const c of r) {
    console.log(`${c.name.padEnd(22)} ${c.passed}/${c.total}  ${c.what}`);
    for (const f of c.failures) console.log(`    FAIL ${f}`);
  }
  const t = total(r);
  console.log(`\n${t.passed}/${t.cases} cases pass`);
  if (t.passed !== t.cases) process.exit(1);
});
