import type { Order } from "./types";

export function endpoint(version: number): string {
  return `/decisions/discounts/v${version}`;
}

export function curlSnippet(origin: string, version: number, order: Order): string {
  return [
    `curl -X POST ${origin}${endpoint(version)} \\`,
    `  -H 'content-type: application/json' \\`,
    `  -d '${JSON.stringify(order)}'`,
  ].join("\n");
}

export function pythonSnippet(origin: string, version: number, order: Order): string {
  return [
    "import httpx",
    "",
    "class DiscountRules:",
    `    def __init__(self, base_url="${origin}"):`,
    "        self.http = httpx.Client(base_url=base_url, timeout=5)",
    "",
    "    def decide(self, version, order):",
    '        r = self.http.post(f"/decisions/discounts/v{version}", json=order)',
    "        r.raise_for_status()",
    "        return r.json()",
    "",
    `result = DiscountRules().decide(${version}, ${JSON.stringify(order)})`,
    'print(result["discount_pct"], result["approval_required"])',
  ].join("\n");
}
