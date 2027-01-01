// Renders the fallback pictures from the running app itself: same scene, same camera.
// Needs `npm run build` first; run `npm run build` again afterwards to pack them.
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { chromium } from "playwright";

const port = 8765;
const server = spawn("python3", ["server.py"], { env: { ...process.env, PORT: String(port) }, stdio: "inherit" });
const browser = await chromium.launch();
mkdirSync("public/stills", { recursive: true });

const SHAPES = { wide: { width: 1440, height: 900, bar: 56, scale: 1.1 }, tall: { width: 390, height: 823, bar: 104, scale: 2 }, mid: { width: 768, height: 960, bar: 56, scale: 1.25 } };
const SHOTS = [
  ["whole", "us", 0, 0], ["whole-90", "us", 0, 90], ["whole-180", "us", 0, 180], ["whole-270", "us", 0, 270],
  ["dial", "us", 1, 0], ["inside", "us", 2, 0], ["home-en", "us", 3, 0], ["home-de", "de", 3, 0],
];

try {
  await new Promise((done) => setTimeout(done, 800));
  for (const [shape, s] of Object.entries(SHAPES)) {
    const context = await browser.newContext({
      viewport: { width: s.width, height: s.height + s.bar }, deviceScaleFactor: s.scale, reducedMotion: "reduce",
    });
    const page = await context.newPage();
    // A strong machine's settings, whatever renders the stills.
    await page.addInitScript(() => Object.defineProperty(navigator, "hardwareConcurrency", { get: () => 8 }));
    for (const [name, market, scene, angle] of SHOTS) {
      await page.goto(`http://127.0.0.1:${port}/${market === "de" ? "de/" : ""}`);
      await page.waitForSelector('html[data-ready="3d"]', { timeout: 120000 });
      await page.addStyleTag({ content: "section .copy, .bar, footer, .leaders, #labels { visibility: hidden !important }" });
      await page.evaluate(([i, a]) => {
        const el = document.querySelectorAll(".scene")[i];
        scrollTo(0, el.getBoundingClientRect().top + scrollY);
        const input = document.querySelector("#angle");
        input.value = String(a);
        input.dispatchEvent(new Event("input"));
      }, [scene, angle]);
      await page.waitForTimeout(1500);
      const png = await page.locator("#canvas").screenshot();
      const webp = await page.evaluate(async (data) => {
        const image = await createImageBitmap(await (await fetch(data)).blob());
        const canvas = new OffscreenCanvas(image.width, image.height);
        canvas.getContext("2d").drawImage(image, 0, 0);
        const blob = await canvas.convertToBlob({ type: "image/webp", quality: 0.8 });
        return [...new Uint8Array(await blob.arrayBuffer())];
      }, `data:image/png;base64,${png.toString("base64")}`);
      writeFileSync(`public/stills/${name}-${shape}.webp`, Buffer.from(webp));
      console.log(name, shape, webp.length);
    }
    await context.close();
  }
} finally {
  await browser.close();
  server.kill();
}
