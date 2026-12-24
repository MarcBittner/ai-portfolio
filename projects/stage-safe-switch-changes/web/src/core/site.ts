import { isSvi, parseConfig, portName } from "./ios";
import type { Device, End, Kind, Site, SiteFiles, Switches } from "./types";

export interface FileError {
  file: "configs" | "cabling" | "devices" | "services" | "shoots" | "admin";
  line: number;
  text: string;
}

export interface SiteRead {
  site: Site;
  errors: FileError[];
  unread: Record<string, { n: number; text: string }[]>;
}

export function minutes(text: string): number | null {
  const m = /^(\d{1,2}):(\d{2})$/.exec(text.trim());
  if (!m || Number(m[2]) > 59) return null;
  const total = Number(m[1]) * 60 + Number(m[2]);
  return total <= 1440 ? total : null;
}

export const clock = (total: number) => {
  const t = total > 1440 ? total - 1440 : total;
  return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
};

export function readSite(files: SiteFiles): SiteRead {
  const errors: FileError[] = [];
  const unread: SiteRead["unread"] = {};
  const switches: Switches = {};
  const opaque: Site["opaque"] = {};

  Object.values(files.configs).forEach((text, i) => {
    const { sw, unread: lines, opaque: odd } = parseConfig(text);
    const fail = (why: string) => errors.push({ file: "configs", line: i + 1, text: why });
    if (!/^[A-Za-z0-9][\w.-]*$/.test(sw.name)) fail(`config ${i + 1} has no hostname line`);
    else if (Object.hasOwn(switches, sw.name)) fail(`two configs say hostname ${sw.name}`);
    else {
      switches[sw.name] = sw;
      unread[sw.name] = lines;
      opaque[sw.name] = odd;
    }
  });

  const rows = (file: "cabling" | "devices" | "services" | "shoots", columns: number, use: (cells: string[], fail: (why: string) => void) => void) =>
    files[file].split(/\r?\n/).forEach((raw, i) => {
      const line = raw.trim();
      if (!line || line.startsWith("#")) return;
      const fail = (text: string) => void errors.push({ file, line: i + 1, text });
      const cells = line.split(",").map((c) => c.trim());
      if (cells.length < columns || cells.slice(0, columns).some((c) => !c)) return fail(`needs ${columns} values with commas between them`);
      use(cells, fail);
    });

  const end = (sw: string, portText: string, fail: (why: string) => void): End | null => {
    if (!Object.hasOwn(switches, sw)) return void fail(`no config for switch ${sw}`), null;
    const port = portName(portText);
    if (!port || isSvi(port) || !Object.hasOwn(switches[sw].ports, port)) return void fail(`${sw} has no port ${portText} in its config`), null;
    return { sw, port };
  };

  const links: Site["links"] = [];
  const cabled = new Set<string>();
  rows("cabling", 2, (cells, fail) => {
    const ends: End[] = [];
    for (const cell of cells.slice(0, 2)) {
      const m = /^(\S+)\s+(.+)$/.exec(cell);
      if (!m) return fail(`write each end as switch, space, port`);
      const e = end(m[1], m[2], fail);
      if (!e) return;
      ends.push(e);
    }
    const [a, b] = ends;
    if (a.sw === b.sw) return fail("both ends are on the same switch");
    for (const e of ends) if (cabled.has(`${e.sw} ${e.port}`)) return fail(`${e.sw} ${e.port} already has a cable`);
    for (const e of ends) cabled.add(`${e.sw} ${e.port}`);
    links.push({ a, b });
  });

  const devices = new Map<string, Device>();
  rows("devices", 4, ([name, sw, port, vlan, poe], fail) => {
    const e = end(sw, port, fail);
    if (!e) return;
    const id = Number(vlan);
    if (!Number.isInteger(id) || id < 1 || id > 4094) return fail(`${vlan} is not a VLAN number`);
    if (poe && poe.toLowerCase() !== "poe") return fail(`the last value can only be poe`);
    if (devices.has(name)) return fail(`${name} is listed twice`);
    if (cabled.has(`${e.sw} ${e.port}`)) return fail(`${sw} ${port} is cabled to another switch`);
    devices.set(name, { name, ...e, vlan: id, poe: Boolean(poe) });
  });

  const services = new Map<string, Site["services"][number]>();
  rows("services", 5, ([name, kind, from, toText, rate], fail) => {
    const to = toText.split(";").map((t) => t.trim()).filter(Boolean);
    const mbps = Number(rate);
    if (!["audio", "video", "office"].includes(kind)) return fail(`kind is audio, video or office, not ${kind}`);
    if (!(mbps > 0) || !Number.isFinite(mbps)) return fail(`${rate} is not a rate in Mbps`);
    for (const d of [from, ...to]) if (!devices.has(d)) return fail(`no device named ${d}`);
    if (services.has(name)) return fail(`${name} is listed twice`);
    if (kind !== "office" && to.some((d) => devices.get(d)!.vlan !== devices.get(from)!.vlan))
      return fail("audio and video are multicast and must stay in one VLAN");
    services.set(name, { name, kind: kind as Kind, from, to, mbps });
  });

  const shoots: Site["shoots"] = [];
  rows("shoots", 4, ([name, startText, endText, usesText], fail) => {
    const start = minutes(startText);
    const stop = minutes(endText);
    if (start === null || stop === null) return fail("write times as 09:00");
    if (stop <= start) return fail("ends before it starts; split a shoot at midnight");
    const uses = usesText.split(";").map((u) => u.trim()).filter(Boolean);
    for (const u of uses) if (!services.has(u)) return fail(`no service named ${u}`);
    shoots.push({ name, start, end: stop, uses });
  });

  const admin = files.admin.trim();
  if (admin && !devices.has(admin)) errors.push({ file: "admin", line: 1, text: `no device named ${admin}` });

  return { site: { switches, opaque, links, devices: [...devices.values()], services: [...services.values()], shoots, admin }, errors, unread };
}
