// The part of a workflow tool's custom-node contract that this node uses: a description that
// declares the settings, and execute() working only through the context it is handed.
export type Option = { name: string; value: string; description: string };
export type Property = { displayName: string; name: string; type: "options"; default: string; options: Option[] };
export type HttpRequest = { method: "GET" | "POST"; url: string; body?: unknown; timeout: number };
export type HttpResponse = { statusCode: number; headers: Record<string, string>; body: any };
export type Item = { json: Record<string, any> };

export interface ExecuteContext {
  getInputData(): Item[];
  getNodeParameter(name: string): string;
  /** Resolves for any HTTP status; rejects only when no answer arrived. */
  helpers: { httpRequest(options: HttpRequest): Promise<HttpResponse> };
  logger: { info(message: string): void };
}

export interface CustomNode {
  description: { displayName: string; name: string; version: number; properties: Property[] };
  execute(this: ExecuteContext): Promise<Item[][]>;
}
