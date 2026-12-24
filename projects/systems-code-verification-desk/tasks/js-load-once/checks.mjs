import { createCache } from "./solution.mjs";

const fail = (msg) => {
  console.log("FAIL: " + msg);
  process.exit(1);
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let loads = 0;
const get = createCache(async (k) => {
  loads++;
  await sleep(10);
  return k.toUpperCase();
});

if (process.argv[2] === "unit") {
  if ((await get("a")) !== "A" || (await get("a")) !== "A" || loads !== 1) fail(`loads=${loads}`);
  let calls = 0;
  const flaky = createCache(async () => {
    if (++calls === 1) throw new Error("down");
    return "ok";
  });
  await flaky("x").catch(() => {});
  if ((await flaky("x")) !== "ok") fail("a failed load was cached");
  console.log("3 assertions passed");
} else {
  const values = await Promise.all(Array.from({ length: 100 }, () => get("b")));
  if (values.some((v) => v !== "B")) fail("wrong value");
  if (loads !== 1) fail(`100 callers arrived together and the loader ran ${loads} times, expected 1`);
  console.log("100 callers arrived together, the loader ran once");
}
