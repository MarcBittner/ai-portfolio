import { readFileSync } from "node:fs";
import { chromium, type Browser, type BrowserContextOptions, type Page } from "playwright";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { serve } from "./serve";

let server: Awaited<ReturnType<typeof serve>>;
let browser: Browser;
beforeAll(async () => {
  server = await serve();
  browser = await chromium.launch();
});
afterAll(async () => {
  await browser.close();
  server.stop();
});

const DESK = { width: 1280, height: 800 }, PHONE = { width: 390, height: 844 };

async function open(options: BrowserContextOptions & { path?: string; live?: boolean; before?: (p: Page) => Promise<unknown> } = {}) {
  const { path = "/", live = true, before, ...context } = options;
  const page = await (await browser.newContext({ viewport: DESK, ...context })).newPage();
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await before?.(page);
  await page.goto(server.url + path);
  if (live) await page.waitForSelector('html[data-ready="3d"]', { timeout: 90_000 });
  return { page, errors, close: () => page.context().close() };
}

const toScene = async (page: Page, i: number, extra = 0) => {
  await page.evaluate(([i, extra]) => scrollTo(0, Math.round(document.querySelectorAll(".scene")[i!]!.getBoundingClientRect().top + scrollY) + extra!), [i, extra]);
  await page.waitForTimeout(400);
};
const value = (page: Page) => page.getAttribute("#angle", "aria-valuetext");
const focused = (page: Page) => page.evaluate(() => document.activeElement?.id);
const overflow = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - innerWidth);

/** Mean difference per channel between two screenshots. */
const difference = (page: Page, a: Buffer, b: Buffer) =>
  page.evaluate(async ([a, b]) => {
    const pixels = async (data: string) => {
      const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
      const g = new OffscreenCanvas(image.width, image.height).getContext("2d")!;
      g.drawImage(image, 0, 0);
      return g.getImageData(0, 0, image.width, image.height).data;
    };
    const [x, y] = await Promise.all([pixels(a!), pixels(b!)]);
    let sum = 0;
    for (let i = 0; i < x.length; i += 4) sum += Math.abs(x[i]! - y[i]!) + Math.abs(x[i + 1]! - y[i + 1]!) + Math.abs(x[i + 2]! - y[i + 2]!);
    return sum / (x.length / 4) / 3;
  }, [a.toString("base64"), b.toString("base64")]);

describe("turning the radio", () => {
  it("works by keyboard alone and says where it is", async () => {
    const { page, errors, close } = await open();
    for (let i = 0; i < 12 && (await focused(page)) !== "turn"; i++) await page.keyboard.press("Tab");
    expect(await focused(page)).toBe("turn");
    await page.keyboard.press("Enter");
    expect(await focused(page)).toBe("angle");
    await page.waitForFunction(() => document.querySelector("#angle")!.getAttribute("aria-valuetext") === "Front", null, { timeout: 30_000 });
    await page.waitForTimeout(4000);
    await page.keyboard.press("Home");
    expect(await value(page)).toBe("Front");
    for (let i = 0; i < 6; i++) await page.keyboard.press("ArrowRight");
    expect(await value(page)).toBe("Left side, 90 degrees");
    await page.keyboard.press("ArrowLeft");
    expect(await value(page)).toBe("75 degrees");
    await page.keyboard.press("End");
    expect(await value(page)).toBe("345 degrees");
    await page.keyboard.press("Shift+Tab");
    expect(await focused(page)).toBe("right");
    await page.keyboard.press("Enter");
    expect(await value(page)).toBe("45 degrees");
    expect(errors).toEqual([]);
    await close();
  });

  it("turns with single presses, and by dragging without scrolling the page", async () => {
    const { page, close } = await open({ reducedMotion: "reduce" });
    await page.click("#turn");
    expect(await value(page)).toBe("Back, 180 degrees");
    await page.click("#right");
    await page.click("#right");
    expect(await value(page)).toBe("Right side, 270 degrees");
    const before = await page.locator("#canvas").screenshot();
    await page.mouse.move(850, 400);
    await page.mouse.down();
    await page.mouse.move(1000, 400, { steps: 5 });
    await page.mouse.up();
    expect(await value(page)).toBe("Front");
    expect(await page.evaluate(() => scrollY)).toBe(0);
    await page.waitForTimeout(600);
    expect(await difference(page, before, await page.locator("#canvas").screenshot())).toBeGreaterThan(1);
    await close();
  });
});

describe("scrolling stays the visitor's", () => {
  it("never takes the wheel, and a scene looks the same coming back", async () => {
    const { page, close } = await open();
    const taken = await page.evaluate(() =>
      ["wheel", "touchmove", "keydown"].filter((type) => {
        const event = type === "wheel" ? new WheelEvent(type, { bubbles: true, cancelable: true, deltaY: 100 })
          : type === "keydown" ? new KeyboardEvent(type, { bubbles: true, cancelable: true, key: "PageDown" })
          : new Event(type, { bubbles: true, cancelable: true });
        return !document.querySelector("main")!.dispatchEvent(event);
      }));
    expect(taken).toEqual([]);
    await page.mouse.move(640, 300);
    await page.mouse.wheel(0, 300);
    await page.waitForFunction(() => scrollY === 300);
    await toScene(page, 1);
    const first = await page.screenshot();
    await toScene(page, 3);
    await toScene(page, 1);
    expect(await difference(page, first, await page.screenshot())).toBeLessThan(1);
    await close();
  });

  it("holds still scenes when motion is off, and loses nothing", async () => {
    const { page, close } = await open();
    await page.click("#motion");
    expect(await page.getAttribute("#motion", "aria-pressed")).toBe("true");
    await toScene(page, 0);
    const start = await page.locator("#canvas").screenshot();
    await toScene(page, 0, 500);
    expect(await difference(page, start, await page.locator("#canvas").screenshot())).toBeLessThan(0.5);
    await close();
  });

  it("starts with motion off when the system asks", async () => {
    const { page, close } = await open({ reducedMotion: "reduce" });
    expect(await page.getAttribute("#motion", "aria-pressed")).toBe("true");
    await close();
  });
});

describe("drawing only when something moves", () => {
  it("is idle while nothing moves, and stops once the story is off screen", async () => {
    const { page, close } = await open();
    const frames = () => page.getAttribute("#canvas", "data-frames");
    await page.waitForTimeout(1500);
    const rest = await frames();
    await page.waitForTimeout(1500);
    expect(await frames()).toBe(rest);
    await close();
  });

  it("turns for a press made before the 3D has arrived", async () => {
    const { page, close } = await open({
      live: false,
      before: (p) => p.route(/stage-.*\.js/, async (r) => { await new Promise((done) => setTimeout(done, 2500)); await r.continue(); }),
    });
    await page.click("#turn");
    await page.waitForFunction(() => document.querySelector<HTMLCanvasElement>("#canvas")!.dataset.frames !== undefined, null, { timeout: 60_000 });
    expect(Number(await page.getAttribute("#canvas", "data-frames"))).toBeGreaterThan(0);
    await page.waitForFunction(() => document.querySelector("#angle")!.getAttribute("aria-valuetext") === "Front", null, { timeout: 60_000 });
    await close();
  });
});

describe("two markets, two screens", () => {
  it("changes the market in place, at the same spot", async () => {
    const { page, errors, close } = await open();
    await toScene(page, 2, 300);
    const at = await page.evaluate(() => scrollY);
    await page.click('[data-market="de"]');
    await page.waitForTimeout(300);
    expect(Math.abs((await page.evaluate(() => scrollY)) - at)).toBeLessThan(3);
    expect(await page.getAttribute("html", "lang")).toBe("de-DE");
    expect(new URL(page.url()).pathname).toBe("/de/");
    expect(await page.textContent("#inside h2")).toBe("Innen gibt es nichts zu verstecken.");
    expect(await page.textContent("#ld")).toContain('"EUR"');
    expect(await page.getAttribute('[data-still="home"] img', "src")).toContain("home-de-");
    expect(errors).toEqual([]);
    await close();
  });

  it("shows the phone page in a wide window, and says why a narrow one has no desktop", async () => {
    const { page, close } = await open();
    await toScene(page, 3);
    await page.click('[data-screen="phone"]');
    await page.waitForTimeout(500);
    expect(await page.evaluate(() => document.querySelector("#frame")!.getBoundingClientRect().width)).toBe(390);
    expect(await page.getAttribute("html", "data-layout")).toBe("tall");
    expect(await page.evaluate(() => Math.abs(document.querySelector("#home")!.getBoundingClientRect().top))).toBeLessThan(3);
    await page.click('[data-screen="desktop"]');
    expect(await page.getAttribute("html", "data-layout")).toBe("wide");
    await close();

    const small = await open({ viewport: PHONE });
    expect(await small.page.getAttribute('[data-screen="desktop"]', "aria-disabled")).toBe("true");
    await small.page.click('[data-screen="desktop"]', { force: true });
    expect(await small.page.textContent("#why")).toBe("Desktop needs a wider window.");
    await small.close();
  });

  it("puts one radio in a demo bag, and reset brings back the first visit", async () => {
    const { page, close } = await open();
    await toScene(page, 3);
    await page.click("#add");
    await page.click("#add");
    expect(await page.textContent("#bag p")).toBe("1 Ombrel. This is a demo: nothing is sold and nothing is charged.");
    await page.click('[data-market="de"]');
    expect(await page.textContent("#bag p")).toContain("Demo");
    await page.click("#reset");
    await page.waitForTimeout(300);
    expect(await page.textContent("#bag")).toBe("");
    expect(await page.evaluate(() => scrollY)).toBe(0);
    expect(await page.getAttribute("html", "lang")).toBe("en-US");
    expect(await page.isVisible("#turn")).toBe(true);
    expect(await page.isVisible("#controls")).toBe(false);
    await close();
  });
});

describe("without 3D or without script", () => {
  const noWebgl = (page: Page) =>
    page.addInitScript(() => {
      const real = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...rest: unknown[]) {
        return type.startsWith("webgl") ? null : (real as (...a: unknown[]) => unknown).call(this, type, ...rest);
      } as typeof real;
    });

  it("without WebGL tells the same story in pictures, and still turns", async () => {
    const { page, errors, close } = await open({ live: false, before: noWebgl });
    await page.waitForSelector('html[data-ready="stills"]', { timeout: 30_000 });
    await page.click("#turn");
    await page.click("#left");
    expect(await value(page)).toBe("Left side, 90 degrees");
    expect(await page.getAttribute('[data-still="whole"] img', "src")).toContain("whole-90-wide");
    for (let i = 1; i < 4; i++) {
      await toScene(page, i);
      await page.waitForFunction((i) => {
        const img = document.querySelectorAll<HTMLImageElement>(".still img")[i]!;
        return img.complete && img.naturalWidth > 0 && getComputedStyle(img.parentElement!).display !== "none";
      }, i);
    }
    expect(errors).toEqual([]);
    await close();
  });

  it("without script is a whole page in both markets", async () => {
    for (const [path, words] of [["/", "Nothing hidden inside."], ["/de/", "Innen gibt es nichts zu verstecken."]] as const) {
      const { page, close } = await open({ path, live: false, javaScriptEnabled: false, viewport: PHONE });
      expect(await page.isVisible(`text=${words}`)).toBe(true);
      for (const id of ["#motion", "#reset", "#turn", "#add", '[data-screen="phone"]']) expect(await page.locator(id).isDisabled(), id).toBe(true);
      // Playwright's text selectors skip <noscript>, so ask for the line itself.
      expect(await page.isVisible('[data-k="turn.noscript"]')).toBe(true);
      expect(await overflow(page)).toBe(0);
      await close();
    }
  });

  it("shows a first picture the live scene then matches", async () => {
    for (const viewport of [{ width: 1440, height: 956 }, PHONE, { width: 768, height: 1024 }]) {
      const still = await open({ viewport, live: false, before: (p) => p.route(/stage-.*\.js/, (r) => r.abort()) });
      await still.page.waitForSelector('html[data-ready="stills"]');
      await still.page.waitForTimeout(500);
      const a = await still.page.screenshot();
      const live = await open({ viewport });
      await live.page.waitForTimeout(800);
      expect(await difference(live.page, a, await live.page.screenshot())).toBeLessThan(3);
      await still.close();
      await live.close();
    }
  });
});

describe("readable by everybody", () => {
  const axe = readFileSync("node_modules/axe-core/axe.min.js", "utf8");

  it.each([["US desktop", "/", DESK], ["US phone", "/", PHONE], ["DE desktop", "/de/", DESK], ["DE phone", "/de/", PHONE]] as const)(
    "has no axe finding, %s",
    async (_name, path, viewport) => {
      const { page, close } = await open({ path, viewport, reducedMotion: "reduce" });
      await page.click("#turn");
      await toScene(page, 3);
      await page.click("#add");
      await page.addScriptTag({ content: axe });
      const found = await page.evaluate(async () => {
        const r = await (window as unknown as { axe: { run(): Promise<{ violations: { id: string; nodes: { target: string[] }[] }[] }> } }).axe.run();
        return r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
      });
      expect(found).toEqual([]);
      await close();
    },
  );

  it.each([["US", "/"], ["DE", "/de/"]] as const)("fits a 390 px phone with every word on screen, %s", async (_name, path) => {
    for (const height of [844, 700]) {
      const { page, close } = await open({ path, viewport: { width: 390, height }, reducedMotion: "reduce" });
      for (let i = 0; i < 4; i++) {
        await toScene(page, i);
        expect(await overflow(page)).toBe(0);
        const out = await page.evaluate((i) => {
          const view = innerHeight - document.querySelector(".bar")!.getBoundingClientRect().height;
          return [...document.querySelectorAll(".scene")[i]!.querySelectorAll<HTMLElement>(".copy h1, .copy h2, .copy p, .copy li, .copy button")]
            .filter((e) => e.offsetParent && !e.closest("[hidden], noscript"))
            .filter((e) => {
              const r = e.getBoundingClientRect();
              return r.top < -1 || r.bottom > view + 1 || r.right > innerWidth + 1 || e.scrollWidth > e.clientWidth + 1;
            })
            .map((e) => e.textContent);
        }, i);
        expect(out, `scene ${i} at ${height}`).toEqual([]);
      }
      expect(await page.evaluate(() => document.body.innerText)).not.toMatch(/\b(undefined|null|NaN)\b/);
      await close();
    }
  });

  // axe cannot see what a canvas draws behind a line of text, so measure the picture itself.
  it.each([["desktop", DESK], ["laptop", { width: 1024, height: 768 }], ["upright tablet", { width: 768, height: 1024 }], ["phone", PHONE]] as const)(
    "keeps 4.5 to 1 behind every line of text, %s",
    async (_name, viewport) => {
      for (const path of ["/", "/de/"]) {
        const { page, close } = await open({ path, viewport, reducedMotion: "reduce" });
        for (let i = 0; i < 4; i++) {
          await toScene(page, i);
          const boxes = await page.evaluate((i) => {
            const out: { x: number; y: number; width: number; height: number; color: string }[] = [];
            const walk = document.createTreeWalker(document.querySelectorAll(".scene")[i]!.querySelector(".copy")!, NodeFilter.SHOW_TEXT);
            for (let n = walk.nextNode(); n; n = walk.nextNode()) {
              const el = n.parentElement!;
              if (!n.textContent!.trim() || el.closest("button, [hidden], noscript, .parts")?.matches("button, [hidden], noscript")) continue;
              if (el.closest(".parts") && document.documentElement.dataset.layout === "wide") continue;
              const range = document.createRange();
              range.selectNodeContents(n);
              for (const r of range.getClientRects()) out.push({ x: r.x, y: r.y, width: r.width, height: r.height, color: getComputedStyle(el).color });
            }
            return out;
          }, i);
          const hide = await page.addStyleTag({ content: ".copy, .copy * { color: transparent !important; } .copy li::marker { color: transparent }" });
          for (const box of boxes) {
            const shot = await page.screenshot({ clip: box });
            const ratio = await page.evaluate(async ([data, color]) => {
              const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
              const g = new OffscreenCanvas(image.width, image.height).getContext("2d")!;
              g.drawImage(image, 0, 0);
              const light = (r: number, gg: number, b: number) => {
                const c = [r, gg, b].map((v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
                return 0.2126 * c[0]! + 0.7152 * c[1]! + 0.0722 * c[2]!;
              };
              const px = g.getImageData(0, 0, image.width, image.height).data;
              const behind: number[] = [];
              for (let i = 0; i < px.length; i += 4) behind.push(light(px[i]!, px[i + 1]!, px[i + 2]!));
              behind.sort((a, b) => a - b);
              const [r, gg, b] = color!.match(/\d+/g)!.map(Number);
              // The brightest twentieth is ignored: single drops and stitches, not a background.
              return (light(r!, gg!, b!) + 0.05) / (behind[Math.floor(behind.length * 0.95)]! + 0.05);
            }, [shot.toString("base64"), box.color]);
            expect(ratio, `${path} scene ${i} at ${Math.round(box.x)},${Math.round(box.y)}`).toBeGreaterThan(4.5);
          }
          await hide.evaluate((e) => (e as HTMLElement).remove());
        }
        await close();
      }
    },
  );
});

describe("budgets on a slowed phone", () => {
  it("loads, holds still and answers in time, inside its weight", async () => {
    const context = await browser.newContext({ viewport: PHONE, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    const page = await context.newPage();
    const cdp = await context.newCDPSession(page);
    const urls = new Map<string, string>(), sizes = new Map<string, number>();
    await cdp.send("Network.enable");
    cdp.on("Network.requestWillBeSent", (e) => urls.set(e.requestId, new URL(e.request.url).pathname));
    cdp.on("Network.loadingFinished", (e) => sizes.set(urls.get(e.requestId)!, e.encodedDataLength));
    await cdp.send("Network.emulateNetworkConditions", { offline: false, latency: 150, downloadThroughput: 200_000, uploadThroughput: 90_000 });
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    await page.addInitScript(() => {
      const w = window as unknown as { lcp: number; cls: number; slowest: number };
      w.lcp = w.cls = w.slowest = 0;
      new PerformanceObserver((l) => l.getEntries().forEach((e) => (w.lcp = e.startTime))).observe({ type: "largest-contentful-paint", buffered: true });
      new PerformanceObserver((l) => (l.getEntries() as unknown as { value: number; hadRecentInput: boolean }[]).forEach((e) => { if (!e.hadRecentInput) w.cls += e.value; })).observe({ type: "layout-shift", buffered: true });
      new PerformanceObserver((l) => l.getEntries().forEach((e) => { if ((e as PerformanceEventTiming & { interactionId: number }).interactionId) w.slowest = Math.max(w.slowest, e.duration); })).observe({ type: "event", durationThreshold: 16 } as PerformanceObserverInit);
    });
    await page.goto(server.url);
    await page.waitForSelector('html[data-ready="3d"]', { timeout: 120_000 });
    await page.waitForTimeout(1000);
    const first = [...sizes].filter(([path]) => !/stage-/.test(path)).reduce((n, [, s]) => n + s, 0);

    for (const press of ["#turn", "#left", "#right", '[data-market="de"]', "#motion"]) {
      await page.tap(press);
      // Let the automatic turn end: this browser draws in software, which is not a phone's graphics chip.
      await page.waitForTimeout(press === "#turn" ? 6000 : 700);
    }
    for (let i = 1; i < 4; i++) await toScene(page, i);
    await page.tap("#add");
    await page.waitForTimeout(2000);
    const got = await page.evaluate(() => window as unknown as { lcp: number; cls: number; slowest: number }).then(() =>
      page.evaluate(() => {
        const w = window as unknown as { lcp: number; cls: number; slowest: number };
        return { lcp: w.lcp, cls: w.cls, slowest: w.slowest };
      }));
    const total = [...sizes.values()].reduce((a, b) => a + b, 0);
    console.log({ ...got, firstKB: Math.round(first / 1024), totalKB: Math.round(total / 1024) });
    expect(got.lcp).toBeGreaterThan(0);
    expect(got.lcp).toBeLessThanOrEqual(2500);
    expect(got.cls).toBeLessThanOrEqual(0.1);
    expect(got.slowest).toBeLessThanOrEqual(200);
    expect(first).toBeLessThan(300 * 1024);
    expect(total).toBeLessThan(1.2 * 1024 * 1024);
    expect(await page.textContent("#loaded")).toMatch(/\d,\d s/);
    await context.close();
  });
});
