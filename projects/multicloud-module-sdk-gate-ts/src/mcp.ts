import { gitlabCi } from "./codegen";
import { draftFix } from "./fix";
import { extras, generate, runPipeline } from "./pipeline";
import { compatFindings, policyFindings, requiredFor } from "./rules";
import { BASE, byId, CHANGES } from "./spec";
import { Change, Cloud } from "./types";

type Args = Record<string, unknown>;

interface Tool {
  name: string;
  description: string;
  inputSchema: object;
  run: (a: Args) => unknown;
}

const idSchema = {
  type: "object",
  properties: { change_id: { type: "string" }, fixed: { type: "boolean", description: "evaluate the drafted fix instead of the change as written" } },
  required: ["change_id"],
};

function resolve(a: Args): Change {
  const c = byId(String(a.change_id));
  if (!c) throw new Error(`unknown change ${String(a.change_id)}`);
  return a.fixed ? draftFix(c).fixed : c;
}

export const TOOLS: Tool[] = [
  {
    name: "list_changes", description: "Open merge requests against the shared module.", inputSchema: { type: "object", properties: {} },
    run: () => CHANGES.map((c) => ({ id: c.id, title: c.title, author: c.author, declaredBump: c.declaredBump })),
  },
  {
    name: "get_module", description: "The released module interface.", inputSchema: { type: "object", properties: {} },
    run: () => ({ name: BASE.name, version: BASE.version, inputs: Object.keys(BASE.inputs) }),
  },
  {
    name: "generate_module", description: "Generate Terraform for one cloud from the typed spec.",
    inputSchema: { ...idSchema, properties: { ...idSchema.properties, cloud: { enum: ["aws", "azure"] } } },
    run: (a) => generate(resolve(a)).find((g) => g.cloud === (a.cloud as Cloud ?? "aws"))?.files,
  },
  { name: "check_policy", description: "Run the policy and compatibility gates.", inputSchema: idSchema, run: (a) => ({ findings: [...policyFindings(resolve(a)), ...compatFindings(resolve(a))] }) },
  { name: "run_pipeline", description: "Run the GitLab pipeline jobs for the change.", inputSchema: idSchema, run: (a) => runPipeline(resolve(a)) },
  { name: "draft_fix", description: "Draft the smallest edit that clears the findings.", inputSchema: idSchema, run: (a) => ({ edits: draftFix(resolve({ change_id: a.change_id })).edits }) },
  {
    name: "plan_release", description: "Required and declared version bump, and the tag a release would create.", inputSchema: idSchema,
    run: (a) => { const c = resolve(a); const p = runPipeline(c); return { required: requiredFor(c), declared: c.declaredBump, tag: p.nextVersion ? `v${p.nextVersion}` : null, pipeline: p.status }; },
  },
];

export const gitlabYaml = (): string => gitlabCi(BASE);
export const generatedExtras = (c: Change) => extras(c);

interface Rpc {
  jsonrpc?: string;
  id?: number | string | null;
  method?: string;
  params?: { name?: string; arguments?: Args };
}

export function handleRpc(req: Rpc): object | null {
  const id = req.id ?? null;
  const ok = (result: unknown) => ({ jsonrpc: "2.0", id, result });
  const err = (code: number, message: string) => ({ jsonrpc: "2.0", id, error: { code, message } });
  switch (req.method) {
    case "initialize":
      return ok({ protocolVersion: "2025-03-26", capabilities: { tools: {} }, serverInfo: { name: "module-platform", version: "0.1.0" } });
    case "notifications/initialized":
      return null;
    case "tools/list":
      return ok({ tools: TOOLS.map(({ name, description, inputSchema }) => ({ name, description, inputSchema })) });
    case "tools/call": {
      const tool = TOOLS.find((t) => t.name === req.params?.name);
      if (!tool) return err(-32602, `unknown tool ${String(req.params?.name)}`);
      try {
        const out = tool.run(req.params?.arguments ?? {});
        return ok({ content: [{ type: "text", text: JSON.stringify(out) }], structuredContent: out, isError: false });
      } catch (e) {
        return ok({ content: [{ type: "text", text: (e as Error).message }], isError: true });
      }
    }
    default:
      return err(-32601, `method not found: ${String(req.method)}`);
  }
}
