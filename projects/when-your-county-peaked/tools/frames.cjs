// Frame times while scrolling through all three shapes with the processor slowed four times.
// Start the app, then: node tools/frames.cjs [address]   (needs Playwright's Chromium)
const { chromium } = require("playwright");

(async () => {
  const browser = await chromium.launch();
  for (const [width, height] of [[1280, 800], [390, 844]]) {
    const page = await browser.newPage({ viewport: { width, height } });
    await page.goto(process.argv[2] || "http://localhost:8080/");
    await page.waitForSelector(".tally", { state: "attached" });
    const session = await page.context().newCDPSession(page);
    await session.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    const times = await page.evaluate(async () => {
      const frame = () => new Promise(requestAnimationFrame);
      const end = 2.4 * innerHeight, out = [];
      let last = await frame();
      for (const way of [1, -1]) {
        for (let k = 0; k <= 150; k++) {
          scrollTo(0, way > 0 ? (end * k) / 150 : end - (end * k) / 150);
          const now = await frame();
          out.push(now - last);
          last = now;
        }
      }
      return out;
    });
    times.sort((a, b) => a - b);
    const at = (q) => times[Math.floor(q * (times.length - 1))].toFixed(1);
    // Frames arrive on screen refreshes, so count how many each one took (16.7 ms at 60 Hz).
    const took = {};
    for (const t of times) {
      const k = Math.max(1, Math.round(t / (1000 / 60)));
      took[k] = (took[k] || 0) + 1;
    }
    console.log(`${width}x${height}: ${times.length} frames, median ${at(0.5)} ms, 95th ${at(0.95)} ms; ` +
      `frames by refreshes taken: ${JSON.stringify(took)}`);
    await page.close();
  }
  await browser.close();
})();
