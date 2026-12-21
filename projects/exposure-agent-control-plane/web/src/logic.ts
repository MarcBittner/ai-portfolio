export interface AgentConfigLike {
  id: string;
  name: string;
  scope: string;
  modules: string[];
  tools: string[];
  require_approval: boolean;
  quarantine_untrusted_text: boolean;
  model: string;
  max_steps: number;
}

export interface ToolMeta {
  id: string;
  module: string;
  write: boolean;
}

export interface StepLike {
  status: string;
}

export const MODULE_IDS = ["intel", "exposure", "risk"];

/** Immediate client-side mirror of the server's config rules; the API remains the authority. */
export function validateConfigClient(config: AgentConfigLike, tools: ToolMeta[]): string[] {
  const errors: string[] = [];
  const id = (config.id || "").trim();
  const name = (config.name || "").trim();
  if (!id || id.length > 48 || !/^[A-Za-z0-9_-]+$/.test(id)) {
    errors.push("id must be 1-48 characters of letters, digits and hyphens");
  }
  if (!name || name.length > 80) {
    errors.push("name must be 1-80 characters");
  }
  if (!Array.isArray(config.modules) || config.modules.length === 0) {
    errors.push("enable at least one module");
  }
  const modules = config.modules || [];
  for (const module of modules) {
    if (!MODULE_IDS.includes(module)) {
      errors.push(`unknown module: ${module}`);
    }
  }
  const enabledTools = config.tools || [];
  if (enabledTools.length === 0) {
    errors.push("enable at least one tool");
  }
  const byId = new Map(tools.map((tool) => [tool.id, tool]));
  for (const toolId of enabledTools) {
    const meta = byId.get(toolId);
    if (!meta) {
      errors.push(`unknown tool: ${toolId}`);
      continue;
    }
    if (!modules.includes(meta.module)) {
      errors.push(`tool ${toolId} needs the ${meta.module} module`);
    }
    if (meta.write && !config.require_approval) {
      errors.push(`write tool ${toolId} requires human approval`);
    }
  }
  if (modules.includes("intel") && !config.quarantine_untrusted_text) {
    errors.push("untrusted feed text quarantine cannot be turned off while the intel module is enabled");
  }
  if (!["gateway", "local"].includes(config.model)) {
    errors.push("model lane must be gateway or local");
  }
  if (!Number.isInteger(config.max_steps) || config.max_steps < 1 || config.max_steps > 12) {
    errors.push("max_steps must be an integer from 1 to 12");
  }
  return errors;
}

export function formatScore(score: number): string {
  const fixed = score.toFixed(2);
  return fixed.replace(/\.?0+$/, "");
}

export function shortHash(hash: string, length = 12): string {
  return hash ? `${hash.slice(0, length)}...` : "";
}

export function stepCounts(steps: StepLike[]): Record<string, number> {
  const counts: Record<string, number> = { ok: 0, pending: 0, skipped: 0, denied: 0 };
  for (const step of steps) {
    counts[step.status] = (counts[step.status] || 0) + 1;
  }
  return counts;
}

export function cloneConfig(config: AgentConfigLike): AgentConfigLike {
  return {
    id: config.id,
    name: config.name,
    scope: config.scope,
    modules: [...config.modules],
    tools: [...config.tools],
    require_approval: config.require_approval,
    quarantine_untrusted_text: config.quarantine_untrusted_text,
    model: config.model,
    max_steps: config.max_steps,
  };
}
