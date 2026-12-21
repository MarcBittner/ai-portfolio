import { COMPONENTS, TOKENS, llmsTxt, readiness } from "./registry.js";
import { findComponent, mapTree, nearestToken } from "./figma.js";
import { SAMPLES } from "./samples.js";

export const TOOLS = [
  { name: "list_components", description: "List components with status and one-line description.", inputSchema: { type: "object", properties: {} } },
  { name: "get_component", description: "Props, enum values, tokens, accessibility notes and an example for one component.", inputSchema: { type: "object", properties: { name: { type: "string" } }, required: ["name"] } },
  { name: "find_component_for_figma_name", description: "Resolve a Figma component name (e.g. Button/Primary/Large) to a registry component.", inputSchema: { type: "object", properties: { name: { type: "string" } }, required: ["name"] } },
  { name: "nearest_token", description: "Nearest design token for a hex colour.", inputSchema: { type: "object", properties: { color: { type: "string" } }, required: ["color"] } },
  { name: "map_figma_sample", description: "Map a bundled Figma sample tree to JSX with findings.", inputSchema: { type: "object", properties: { sample: { type: "string", enum: Object.keys(SAMPLES) } }, required: ["sample"] } },
];

function call(name: string, a: Record<string, unknown>): unknown {
  switch (name) {
    case "list_components":
      return COMPONENTS.map((c) => ({ name: c.name, status: c.status, replacedBy: c.replacedBy, description: c.description ?? null }));
    case "get_component": {
      const c = COMPONENTS.find((x) => x.name.toLowerCase() === String(a.name).toLowerCase());
      if (!c) throw new Error(`unknown component "${a.name}"`);
      return c;
    }
    case "find_component_for_figma_name": {
      const c = findComponent(String(a.name));
      return c ? { match: c.name, status: c.status, replacedBy: c.replacedBy ?? null } : { match: null };
    }
    case "nearest_token": {
      const v = String(a.color ?? "");
      if (!/^#[0-9a-fA-F]{6}$/.test(v)) throw new Error("color must be #rrggbb");
      return { ...nearestToken(v), value: TOKENS[nearestToken(v).token] };
    }
    case "map_figma_sample": {
      const s = Object.hasOwn(SAMPLES, String(a.sample)) ? SAMPLES[String(a.sample)] : undefined;
      if (!s) throw new Error(`unknown sample "${a.sample}"`);
      return mapTree(s.tree);
    }
    default:
      throw new Error(`unknown tool "${name}"`);
  }
}

export function rpc(req: any): any {
  const id = req?.id ?? null;
  const ok = (result: unknown) => ({ jsonrpc: "2.0", id, result });
  const err = (code: number, message: string) => ({ jsonrpc: "2.0", id, error: { code, message } });
  if (!req || req.jsonrpc !== "2.0" || typeof req.method !== "string") return err(-32600, "invalid request");
  switch (req.method) {
    case "initialize":
      return ok({ protocolVersion: "2024-11-05", serverInfo: { name: "design-system-agent-bridge", version: "0.1.0" }, capabilities: { tools: {} } });
    case "tools/list":
      return ok({ tools: TOOLS });
    case "tools/call": {
      try {
        const out = call(String(req.params?.name), req.params?.arguments ?? {});
        return ok({ content: [{ type: "text", text: JSON.stringify(out, null, 2) }], isError: false });
      } catch (e) {
        return ok({ content: [{ type: "text", text: (e as Error).message }], isError: true });
      }
    }
    default:
      return err(-32601, `method not found: ${req.method}`);
  }
}

export { llmsTxt, readiness };
