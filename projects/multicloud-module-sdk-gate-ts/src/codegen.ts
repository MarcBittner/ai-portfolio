import { Cloud, Input, ModuleSpec } from "./types";

const lit = (v: unknown): string => {
  if (v === null) return "null";
  if (typeof v === "string") return JSON.stringify(v);
  if (typeof v === "object") return Object.keys(v as object).length === 0 ? "{}" : JSON.stringify(v);
  return String(v);
};

const tfType = (t: Input["type"]): string => (t === "map" ? "map(string)" : t);

export function variablesTf(spec: ModuleSpec): string {
  return Object.entries(spec.inputs)
    .map(([name, i]) => {
      const lines = [`variable "${name}" {`, `  type = ${tfType(i.type)}`];
      if (i.default !== undefined) lines.push(`  default = ${lit(i.default)}`);
      lines.push("}");
      return lines.join("\n");
    })
    .join("\n\n") + "\n";
}

export function mainTf(spec: ModuleSpec, cloud: Cloud): string {
  const byResource = new Map<string, string[]>();
  for (const [name, i] of Object.entries(spec.inputs)) {
    const map = i[cloud];
    if (!map) continue;
    const lines = byResource.get(map.resource) ?? [];
    lines.push(`  ${map.attr} = ${map.expr}  # input: ${name}`);
    byResource.set(map.resource, lines);
  }
  return [...byResource.entries()].map(([res, lines]) => `resource "${res}" "this" {\n${lines.join("\n")}\n}`).join("\n\n") + "\n";
}

const camel = (s: string): string => s.replace(/_([a-z])/g, (_, c: string) => c.toUpperCase());
const tsType = (t: Input["type"]): string => (t === "map" ? "Record<string, string>" : t);

export function sdkTs(spec: ModuleSpec): string {
  const fields = Object.entries(spec.inputs)
    .map(([n, i]) => `  ${camel(n)}${i.required || i.default !== undefined ? "" : "?"}: ${tsType(i.type)};`)
    .join("\n");
  const iface = spec.name.split("-").map((w) => w[0].toUpperCase() + w.slice(1)).join("");
  const keys = Object.keys(spec.inputs).map((n) => `    ${n}: i.${camel(n)},`).join("\n");
  return `export interface ${iface}Inputs {\n${fields}\n}\n\n` +
    `export function ${camel(spec.name.replace(/-/g, "_"))}(cloud: "aws" | "azure", i: ${iface}Inputs) {\n` +
    `  return {\n    source: \`git::https://gitlab.example.internal/platform/modules//${spec.name}/\${cloud}?ref=v${spec.version}\`,\n${keys}\n  };\n}\n`;
}

export function compositionTf(spec: ModuleSpec): string {
  const args = Object.entries(spec.inputs)
    .filter(([, i]) => i.required)
    .map(([n]) => `  ${n} = "reports-2026"`)
    .join("\n");
  return (["aws", "azure"] as Cloud[])
    .map((c) => `module "reports_${c}" {\n  source = "git::https://gitlab.example.internal/platform/modules//${spec.name}/${c}?ref=v${spec.version}"\n${args}\n  tags = local.platform_tags\n}`)
    .join("\n\n") + "\n";
}

export function gitlabCi(spec: ModuleSpec): string {
  return `stages: [validate, policy, test, release]

validate:
  stage: validate
  script: [npm run generate, terraform fmt -check -recursive, terraform validate]

policy-gate:
  stage: policy
  script: [npm run policy -- --fail-on-finding]

contract-compat:
  stage: test
  script: [npm run semver-check -- --base v${spec.version} --declared "$DECLARED_BUMP"]

release:
  stage: release
  rules:
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
      when: manual
  script: [npm run release -- --tag "$NEXT_VERSION"]
`;
}
