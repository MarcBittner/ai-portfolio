import { Desk } from "./router";

export interface ApiGatewayEvent {
  requestContext: { http: { method: string; path: string } };
  headers?: Record<string, string>;
  queryStringParameters?: Record<string, string>;
  body?: string;
}

const desk = new Desk();

export async function handler(event: ApiGatewayEvent) {
  let body: unknown;
  try { body = event.body ? JSON.parse(event.body) : undefined; } catch { return { statusCode: 400, body: '{"error":"invalid JSON"}' }; }
  const headers: Record<string, string> = {};
  for (const [k, v] of Object.entries(event.headers ?? {})) headers[k.toLowerCase()] = v;
  const res = desk.handle({ method: event.requestContext.http.method, path: event.requestContext.http.path, query: event.queryStringParameters ?? {}, headers, body });
  return { statusCode: res.status, headers: { "content-type": "application/json" }, body: JSON.stringify(res.body) };
}
