export type Mode = "persistent" | "disposable";
export type Layout = "base" | "renamed" | "moved" | "menu";

export interface A11yNode {
  id: string; role: string; name: string;
  x: number; y: number; w: number; h: number;
  interactive: boolean; value?: string; focused?: boolean;
}

export interface Screen {
  id: string; mode: Mode; variant: Layout; controller: "agent" | "human";
  page: "login" | "dashboard"; logged_in: boolean; files: string[]; dirs: string[]; a11y: A11yNode[];
}

export interface ActResult { result: { ok: boolean; note: string; out?: string }; screen: Screen }

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

type Fetch = typeof fetch;

export class ScreenClient {
  constructor(private base: string, private f: Fetch = fetch) {
    this.base = base.replace(/\/$/, "");
  }

  private async call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
    const r = await this.f(this.base + path, {
      method,
      headers: { "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const j = (await r.json().catch(() => ({}))) as { detail?: string };
    if (!r.ok) throw new ApiError(r.status, j.detail ?? `HTTP ${r.status}`);
    return j as T;
  }

  create(opts: { mode?: Mode; variant?: Layout; workspace?: string } = {}): Promise<Screen> {
    return this.call("/api/screens", "POST", opts);
  }
  state(id: string): Promise<Screen> { return this.call(`/api/screens/${id}`); }
  async screenshot(id: string): Promise<string> {
    const r = await this.f(`${this.base}/api/screens/${id}/screenshot.svg`);
    if (!r.ok) throw new ApiError(r.status, "screenshot failed");
    return r.text();
  }
  click(id: string, x: number, y: number, as: "agent" | "human" = "agent"): Promise<ActResult> {
    return this.call(`/api/screens/${id}/act`, "POST", { type: "click", x, y, as });
  }
  type(id: string, text: string, submit = false, as: "agent" | "human" = "agent"): Promise<ActResult> {
    return this.call(`/api/screens/${id}/act`, "POST", { type: "type", text, submit, as });
  }
  takeover(id: string): Promise<Screen> { return this.call(`/api/screens/${id}/takeover`, "POST"); }
  resume(id: string): Promise<Screen> { return this.call(`/api/screens/${id}/resume`, "POST"); }
  restart(id: string): Promise<Screen> { return this.call(`/api/screens/${id}/restart`, "POST"); }
  destroy(id: string): Promise<{ deleted: string }> { return this.call(`/api/screens/${id}`, "DELETE"); }

  find(screen: Screen, name: string): A11yNode | undefined {
    return screen.a11y.find((n) => n.interactive && n.name.toLowerCase() === name.toLowerCase());
  }

  async clickByName(id: string, name: string): Promise<ActResult> {
    const n = this.find(await this.state(id), name);
    if (!n) throw new ApiError(404, `no interactive element named '${name}'`);
    return this.click(id, Math.round(n.x + n.w / 2), Math.round(n.y + n.h / 2));
  }
}

export class McpClient {
  private id = 0;
  constructor(private url: string, private f: Fetch = fetch) {}

  private async rpc(method: string, params: unknown = {}): Promise<any> {
    const r = await this.f(this.url, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ jsonrpc: "2.0", id: ++this.id, method, params }),
    });
    const j = (await r.json()) as { result?: any; error?: { message: string } };
    if (j.error) throw new ApiError(r.status, j.error.message);
    return j.result;
  }

  async tools(): Promise<string[]> {
    return (await this.rpc("tools/list")).tools.map((t: { name: string }) => t.name);
  }

  async call<T = unknown>(name: string, args: Record<string, unknown> = {}): Promise<T> {
    const res = await this.rpc("tools/call", { name, arguments: args });
    const text = res.content[0].text as string;
    if (res.isError) throw new ApiError(409, text);
    return JSON.parse(text) as T;
  }
}
