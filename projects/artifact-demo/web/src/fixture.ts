import type { Design, Finding, Layout, Proposal, State } from "./types";

export const design: Design = {
  parts: {
    U1: { value: "MCU-32", footprint: "Package_QFP:LQFP-32", fields: {} },
    C1: { value: "10uF", footprint: "Capacitor_SMD:C_0805", fields: {} },
    R1: { value: "47k", footprint: "Resistor_SMD:R_0402", fields: {} },
  },
  nets: {
    "+3V3": [
      { ref: "U1", pin: "1", function: "VDD" },
      { ref: "C1", pin: "1", function: "" },
      { ref: "R1", pin: "1", function: "" },
    ],
    I2C_SDA: [
      { ref: "U1", pin: "20", function: "SDA" },
      { ref: "R1", pin: "2", function: "" },
    ],
    GND: [
      { ref: "U1", pin: "2", function: "GND" },
      { ref: "C1", pin: "2", function: "" },
    ],
  },
};

export const layout: Layout = {
  width: 1000,
  height: 600,
  parts: { U1: [400, 250], C1: [250, 300], R1: [550, 250] },
  buses: { "+3V3": 120, I2C_SDA: 380, GND: 540 },
  new_part_offset: [-70, 0],
};

export const findings: Finding[] = [
  { id: "decoupling:U1:+3V3", rule: "decoupling", ref: "U1", net: "+3V3", severity: "error", title: "U1 has no decoupling capacitor", detail: "d", measured: {} },
  { id: "i2c-pullup:R1:I2C_SDA", rule: "i2c-pullup", ref: "R1", net: "I2C_SDA", severity: "error", title: "I2C_SDA pull-up out of range", detail: "d", measured: {} },
];

export const edited: Design = {
  parts: { ...design.parts, C2: { value: "100nF", footprint: "Capacitor_SMD:C_0402", fields: {} } },
  nets: {
    ...design.nets,
    "+3V3": [...design.nets["+3V3"], { ref: "C2", pin: "1", function: "" }],
    GND: [...design.nets.GND, { ref: "C2", pin: "2", function: "" }],
  },
};

export const ghost = {
  design: edited,
  diff: [{ kind: "added" as const, ref: "C2", detail: "100nF on +3V3 / GND" }],
  positions: { C2: [330, 250] as [number, number] },
  added: ["C2"],
  changed: [],
};

export const proposal: Proposal = {
  id: "p1",
  finding_id: findings[0].id,
  rule: "decoupling",
  status: "pending",
  source: "rules",
  label: "Rules engine (no model)",
  change: { action: "add_decoupling", ref: "U1", net: "+3V3", value: "100nF" },
  reason: "Smallest standard value that passes every check.",
  verified: true,
  check: "ok",
  note: null,
  reviewer: null,
  ghost,
};

export const baseState: State = {
  design,
  layout,
  findings,
  rules: [
    { rule: "decoupling", title: "Decoupling", kind: "signal", reviewer: { name: "Tomas Weiss", role: "Signal lead" }, open: 1 },
    { rule: "i2c-pullup", title: "I2C pull-up timing", kind: "signal", reviewer: { name: "Tomas Weiss", role: "Signal lead" }, open: 1 },
  ],
  proposals: [],
  checkpoints: [{ id: "v1", name: "Imported board", reviewer: null, finding_id: null, diff: [], at: "00:00:00 UTC", findings_open: 2 }],
  bom: { gate: "blocked", open_findings: 2, rows: [{ ref: "U1", value: "MCU-32", footprint: "Package_QFP:LQFP-32", fields: "" }] },
  reviewers: [{ name: "Tomas Weiss", role: "Signal lead" }],
  model_available: false,
};
