// All patents, companies and register entries are invented.
export const AS_OF = "2026-12-30";

export interface Patent { id: string; title: string; abstract: string; owner: string; filed: string }

const p = (id: string, title: string, abstract: string, owner: string, filed: string): Patent =>
  ({ id, title, abstract, owner, filed });

export const CORPUS: Patent[] = [
  p("DM-1001", "Split pump seal with a flush channel", "A mechanical seal for a slurry pump, split in two halves, flushed through a channel in the stator.", "Alder Pump Works", "2016-05-02"),
  p("DM-1002", "Spring-loaded pump seal cartridge", "A cartridge seal for a pump shaft that keeps face pressure with wave springs.", "Bramble Fluidics", "2014-09-18"),
  p("DM-1003", "Pump seal wear sensor", "A pump seal with a buried conductor that reports face wear before a leak.", "Cobalt Harbor Labs", "2019-02-11"),
  p("DM-1004", "Ceramic pump seal face", "A seal face of silicon carbide for abrasive pump service.", "Alder Pump Works", "2004-03-30"),
  p("DM-1005", "Magnetic pump seal barrier", "A barrier fluid held around a pump shaft seal by permanent magnets.", "Dunlin Motion", "2017-07-25"),
  p("DM-1006", "Battery pack cooling plate", "A cooling plate with branching channels under battery cells.", "Eskerline Energy", "2018-11-06"),
  p("DM-1007", "Battery cooling by immersion", "Battery cells immersed in a dielectric fluid that is pumped through a radiator.", "Fennel Grid", "2020-01-14"),
  p("DM-1008", "Folding drone arm lock", "A latch that locks a folding drone arm and reports when it is open.", "Gorsefield Aero", "2015-06-09"),
];

// The new source, as it arrives: its own field names, codes and date styles.
export const REGISTER: Record<string, Record<string, string>> = {
  "DM-1001": { doc: "DM-1001", st: "LAPSED-FEE", st_date: "14/03/2024", holder_now: "Alder Pump Works" },
  "DM-1002": { doc: "DM-1002", st: "ACTIVE", st_date: "22/10/2026", holder_now: "Heron Seal Holdings" },
  "DM-1003": { doc: "DM-1003", st: "ACTIVE", st_date: "17/08/2026", holder_now: "Cobalt Harbor Labs" },
  "DM-1005": { doc: "DM-1005", st: "SUSP-7", st_date: "03/04/2025", holder_now: "Dunlin Motion" },
  "DM-1006": { doc: "DM-1006", st: "ACTIVE", st_date: "29/11/2026", holder_now: "Fennel Grid" },
  "DM-1007": { doc: "DM-1007", st: "LAPSED-FEE", st_date: "02/05/2026", holder_now: "Fennel Grid" },
  "DM-1008": { doc: "DM-1008", st: "ACTIVE", st_date: "13/06/2026", holder_now: "Gorsefield Aero", note: "licence recorded" },
};
