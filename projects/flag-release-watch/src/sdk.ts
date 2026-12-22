import { get, type ClientRequest } from "node:http";
import type { Flag } from "./types";

export interface Applied {
  version: number;
  at: number;
  replay: boolean;
}

/** A small server-side SDK: holds its own copy of the flags and resumes from the last event it saw. */
export class SdkClient {
  readonly flags = new Map<string, Flag>();
  version = 0;
  connected = false;
  private lastId = "";
  private req: ClientRequest | null = null;
  private timer: NodeJS.Timeout | null = null;
  private stopped = false;

  constructor(private url: string, private onApply: (a: Applied) => void = () => {}) {}

  connect(): void {
    if (this.stopped) return;
    const headers: Record<string, string> = this.lastId ? { "last-event-id": this.lastId } : {};
    const req = get(this.url, { headers, agent: false }, (res) => {
      if (res.statusCode !== 200) {
        res.resume();
        this.retry(req, 1000);
        return;
      }
      this.connected = true;
      let buffer = "";
      res.setEncoding("utf8");
      res.on("data", (chunk: string) => {
        buffer += chunk;
        let end: number;
        while ((end = buffer.indexOf("\n\n")) >= 0) {
          this.read(buffer.slice(0, end));
          buffer = buffer.slice(end + 2);
        }
      });
      res.on("close", () => this.retry(req, 1000));
    });
    req.on("error", () => this.retry(req, 1000));
    this.req = req;
  }

  private retry(from: ClientRequest, ms: number): void {
    if (from !== this.req) return;
    this.req = null;
    this.connected = false;
    this.timer = setTimeout(() => this.connect(), ms);
  }

  private read(frame: string): void {
    const field = (name: string) => frame.split("\n").find((l) => l.startsWith(`${name}: `))?.slice(name.length + 2);
    const event = field("event");
    const data = field("data");
    if (!event || !data) return;
    const body = JSON.parse(data);
    this.lastId = field("id") ?? this.lastId;
    if (event === "snapshot") {
      this.flags.clear();
      for (const f of body.flags as Flag[]) this.flags.set(f.key, f);
      this.version = body.version;
    } else if (body.version > this.version) {
      this.flags.set(body.flag.key, body.flag);
      this.version = body.version;
      this.onApply({ version: body.version, at: body.at, replay: body.replay });
    }
  }

  cut(offlineMs: number): void {
    const req = this.req;
    this.req = null;
    this.connected = false;
    if (this.timer) clearTimeout(this.timer);
    req?.destroy();
    this.timer = setTimeout(() => this.connect(), offlineMs);
  }

  stop(): void {
    this.stopped = true;
    if (this.timer) clearTimeout(this.timer);
    this.req?.destroy();
    this.req = null;
    this.connected = false;
  }
}
