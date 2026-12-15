// @vitest-environment node
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { build } from "vite";
import { describe, expect, it } from "vitest";
import { initialJsGzipBytes, JS_BUDGET_BYTES, readManifest } from "./budget";

describe("initial JS budget", () => {
  it("keeps the entry chunk and its static imports at or under 200 KB gzip", async () => {
    const out = mkdtempSync(join(tmpdir(), "emergent-build-"));
    await build({
      root: join(process.cwd(), "web"),
      logLevel: "silent",
      build: { outDir: out, emptyOutDir: true, manifest: true },
    });
    const manifest = readManifest(out);
    expect(manifest["index.html"]?.isEntry).toBe(true);
    const bytes = initialJsGzipBytes(out, manifest);
    expect(bytes).toBeGreaterThan(20_000);
    expect(bytes).toBeLessThanOrEqual(JS_BUDGET_BYTES);
    expect(manifest["preview.html"]?.isEntry).toBe(true);
    expect(initialJsGzipBytes(out, manifest, "preview.html")).toBeLessThan(40_000);
  });
});
