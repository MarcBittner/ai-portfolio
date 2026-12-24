// The rules in updater.ts are a model. Here the real electron-updater answers the same questions.
import childProcess from "node:child_process";
import { EventEmitter } from "node:events";
import { createServer, get, type Server } from "node:http";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import os, { tmpdir } from "node:os";
import { join } from "node:path";
import { afterAll, afterEach, beforeAll, expect, it, vi } from "vitest";
import { correctFeed, withFeed } from "../src/core/feed.ts";
import type { Build, InstalledGroup } from "../src/core/types.ts";
import { checkForUpdate, kernelVersion, signatureStatus } from "../src/core/updater.ts";
import { DAY, group, installed, sample, sampleFiles } from "./helpers.ts";

const require = createRequire(import.meta.url);
const Module = require("node:module");
const load = Module._load;
Module._load = (name: string, ...rest: unknown[]) =>
  name === "electron" ? { autoUpdater: new EventEmitter() } : load(name, ...rest);
const { NsisUpdater } = require("electron-updater/out/NsisUpdater");
const { MacUpdater } = require("electron-updater/out/MacUpdater");
const { HttpExecutor, configureRequestOptions, configureRequestUrl } = require("builder-util-runtime");
const { verifySignature } = require("electron-updater/out/windowsExecutableCodeSignatureVerifier");

class NodeExecutor extends HttpExecutor {
  createRequest(options: object, callback: (response: unknown) => void) {
    return get({ ...options, agent: false }, callback as never);
  }

  // The same body as ElectronHttpExecutor.download, which cannot load outside Electron.
  async download(url: URL, destination: string, options: { headers?: object; cancellationToken: never }) {
    return await (options.cancellationToken as { createPromise(f: unknown): Promise<string> }).createPromise(
      (resolve: (path: string) => void, reject: (error: Error) => void, onCancel: unknown) => {
        const request = { headers: options.headers || undefined, redirect: "manual" };
        configureRequestUrl(url, request);
        configureRequestOptions(request);
        this.doDownload(request, { destination, options, onCancel, responseHandler: null,
          callback: (error: Error | null) => (error ? reject(error) : resolve(destination)) }, 0);
      });
  }
}

let server: Server;
let base = "";
let served = new Map<string, Uint8Array | string>();
const root = mkdtempSync(join(tmpdir(), "reach-"));

beforeAll(async () => {
  server = createServer((request, response) => {
    const body = served.get(decodeURIComponent(new URL(request.url!, "http://x").pathname.slice(1)));
    response.writeHead(body === undefined ? 404 : 200).end(body);
  });
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
  base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
});
afterAll(() => { server.close(); rmSync(root, { recursive: true, force: true }); });
afterEach(() => vi.restoreAllMocks());

const quiet = { info() {}, warn() {}, error() {}, debug() {} };

/** Runs the library as this installed copy; answers "updates", "none" or its error text. */
async function real(build: Build, g: InstalledGroup): Promise<string> {
  const home = mkdtempSync(join(root, "app-"));
  const config = join(home, "app-update.yml");
  writeFileSync(config, JSON.stringify({ provider: "generic", url: base, updaterCacheDirName: "cache",
    ...(g.platform === "win" && g.trusts.length ? { publisherName: g.trusts } : {}) }));
  const app = { version: g.version, name: "x", isPackaged: true, appUpdateConfigPath: config, userDataPath: home,
    baseCachePath: home, whenReady: async () => {}, relaunch() {}, quit() {}, onQuit() {} };
  vi.spyOn(process, "platform", "get").mockReturnValue(g.platform === "win" ? "win32" : "darwin");
  vi.spyOn(process, "arch", "get").mockReturnValue(g.arch);
  const updater = new (g.platform === "win" ? NsisUpdater : MacUpdater)(null, app);
  Object.assign(updater, { httpExecutor: new NodeExecutor(), logger: quiet, autoDownload: false, autoInstallOnAppQuit: false,
    disableDifferentialDownload: true, disableWebInstaller: true, updateConfigPath: config });
  updater.on("error", () => {});
  updater.isUpdateSupported = (info: { minimumSystemVersion?: string }) => {
    vi.spyOn(os, "release").mockReturnValue(kernelVersion(g.platform, g.os));
    return updater.checkIfUpdateSupported(info);
  };
  if (g.platform === "mac") updater.updateDownloaded = async () => [];
  updater._verifyUpdateCodeSignature = (names: string[], path: string) => {
    const signature = build.files.find((f) => f.win)!.win!.signature;
    const status = signatureStatus(signature, DAY);
    const answer = { Status: status === "Valid" ? 0 : 1, Path: path, SignerCertificate: { Subject: signature.subjectText } };
    const spy = vi.spyOn(childProcess, "execFile").mockImplementation(
      ((_file: string, _args: string[], _options: object, done: (...a: unknown[]) => void) =>
        done(null, JSON.stringify(answer), "")) as never);
    return verifySignature(names, path, quiet).finally(() => spy.mockRestore());
  };
  try {
    const found = await updater.checkForUpdates();
    if (!found.isUpdateAvailable) return "none";
    await updater.downloadUpdate();
    return "updates";
  } catch (error) {
    return (error as Error).message;
  }
}

async function compare(build: Build, folder: string, groups: InstalledGroup[]) {
  served = new Map<string, Uint8Array | string>(sampleFiles(folder).map((f) => [f.name, f.bytes]));
  served.set(build.feedName, build.feedText!);
  for (const g of groups.filter((g) => g.platform === build.platform)) {
    const answer = await real(build, g);
    const ours = checkForUpdate(build, g, DAY);
    const label = `${folder} ${g.platform} ${g.arch} ${g.version}: library said "${answer.slice(0, 160)}", desk said ${ours.kind}`;
    if (answer === "none") expect(["current", "held"], label).toContain(ours.kind);
    // The library cannot see an app that will not open after it is installed.
    else if (answer === "updates") expect(["updates", "emulated", "breaks"], label).toContain(ours.kind);
    else {
      expect(["refuses", "locked"], label).toContain(ours.kind);
      expect(answer.startsWith(ours.log.split(/[:"]/)[0]!), `${label} / ${ours.log}`).toBe(true);
    }
  }
}

const more = [
  group({ trusts: [] }), group({ trusts: ["Cuebird Inc"] }), group({ trusts: ["Nobody", "Cuebird Inc"] }),
  group({ trusts: ["CN=Cuebird Inc, O=Cuebird Inc, L=Galway, C=IE"] }), group({ trusts: ["CN=Cuebird Inc, O=Other"] }),
  group({ version: "1.9.0", trusts: ["Cuebird Inc"] }), group({ version: "2.0.0" }), group({ arch: "arm64", trusts: ["Cuebird Inc"] }),
];

for (const id of ["signed-by-hand", "bridge", "rebuilt", "two-mac-runners"]) {
  it(`${id}: the library and the desk agree, before and after the feed is corrected`, async () => {
    const release = await sample(id);
    for (const build of [release.win, release.mac]) {
      if (!build) continue;
      await compare(build, id, [...installed, ...more]);
      await compare(withFeed(build, correctFeed(build).text), id, [...installed, ...more]);
    }
  });
}

it("odd feeds: the library and the desk agree", async () => {
  const { win, mac } = await sample("two-mac-runners");
  const text = win!.feedText!;
  for (const odd of [
    "version: [1.8", "version: 1.8.6\nfiles:\n  - url: Cuebird-Setup-1.8.6.exe\n", text.replaceAll("Setup-1.8.6", "gone"),
    text.replace("version: 1.8.6", "version: 1.9"), text.replace("version: 1.8.6", "version: 1.8.0"),
    `${text}minimumSystemVersion: 10.0.22000\n`, `${text}minimumSystemVersion: 10.0\n`, `${text}stagingPercentage: 0\n`,
    text.replace(/files:\n(  .*\n)+/, ""),
  ]) await compare(withFeed(win!, odd), "two-mac-runners", installed);
  for (const min of ["21.0.0", "12.0.0", "12.0"]) {
    await compare(withFeed(mac!, `${mac!.feedText}minimumSystemVersion: ${min}\n`), "two-mac-runners", installed);
  }
});
