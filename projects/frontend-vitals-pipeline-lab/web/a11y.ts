export interface Finding {
  rule: string;
  help: string;
  nodes: number;
}

export async function audit(el: Element, opts: { contrast: boolean }): Promise<Finding[]> {
  const axe = (await import("axe-core")).default;
  const res = await axe.run(el as HTMLElement, {
    rules: { "color-contrast": { enabled: opts.contrast } },
  });
  return res.violations.map((v) => ({ rule: v.id, help: v.help, nodes: v.nodes.length }));
}
