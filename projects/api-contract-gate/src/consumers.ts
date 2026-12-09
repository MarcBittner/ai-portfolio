// Stand-ins for code other teams keep in the same monorepo.
export type Consumer = { team: string; file: string; code: string };

export const CONSUMERS: Consumer[] = [
  {
    team: "console-ui",
    file: "console-ui.ts",
    code: `import type { Client } from "./client";

export async function serviceRows(api: Client) {
  const { items } = await api.listServices({ region: "us-east" });
  return items.map((s) => {
    const badge: { provisioning: string; running: string; stopped: string } = { provisioning: "blue", running: "green", stopped: "grey" };
    return { name: s.name, color: badge[s.state], url: s.endpoint ?? "" };
  });
}
`,
  },
  {
    team: "billing",
    file: "billing.ts",
    code: `import type { Client } from "./client";

export async function invoiceLine(api: Client, serviceId: string) {
  const usage = await api.getUsage({ serviceId, month: "2026-11" });
  return usage.computeUnitHours * 0.22 + usage.storageGb * 0.04;
}
`,
  },
  {
    team: "onboarding",
    file: "onboarding.ts",
    code: `import type { Client } from "./client";

export async function firstService(api: Client, name: string) {
  const created = await api.createService({ body: { name, region: "us-east" } });
  return (await api.getService({ serviceId: created.id })).endpoint;
}
`,
  },
];
