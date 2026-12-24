import type { ReleaseFile } from "./types.ts";

export const SAMPLE_DAY = "2026-03-16";
export const SAMPLE_OLD_CERT_UNTIL = "2026-04-30";

export const SAMPLES = [
  { id: "signed-by-hand", label: "Cuebird 1.9.0, Windows signed by hand" },
  { id: "two-mac-runners", label: "Cuebird 1.8.6, macOS built on two runners" },
] as const;

export const SAMPLE_INSTALLED = `platform,arch,version,os,trusts,users,weekly_open_pct
win,x64,1.8.4,10.0.26100,Cuebird Software Ltd,412,62
win,x64,1.7.2,10.0.19045,Cuebird Software Ltd,96,35
win,x64,1.5.0,10.0.19045,,31,20
mac,arm64,1.8.4,15.3,K7Q4V2M9TX,538,64
mac,x64,1.8.4,13.6,K7Q4V2M9TX,121,48
mac,arm64,1.7.2,14.5,K7Q4V2M9TX,64,30
mac,x64,1.7.2,11.7,K7Q4V2M9TX,17,25
`;

export async function fetchSample(id: string): Promise<ReleaseFile[]> {
  const load = async (path: string) => {
    const response = await fetch(`samples/${path}`).catch(() => {
      throw new Error("The sample files did not load. Check your connection, then press Reset sample data.");
    });
    if (!response.ok) throw new Error(`Sample file ${path} did not load (${response.status}).`);
    return response;
  };
  const index = (await (await load("index.json")).json()) as Record<string, string[]>;
  return Promise.all((index[id] ?? []).map(async (name) => ({
    name, bytes: new Uint8Array(await (await load(`${id}/${name}`)).arrayBuffer()),
  })));
}
