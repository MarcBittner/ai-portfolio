import { NextRequest } from "next/server";
import { middleware } from "../middleware";

const mockAuth = { getUser: jest.fn(), signInAnonymously: jest.fn() };
jest.mock("@supabase/ssr", () => ({ createServerClient: jest.fn(() => ({ auth: mockAuth })) }));

const USER = { id: "11111111-2222-3333-4444-555555555555" };
const call = (method: string, headers: Record<string, string> = {}) =>
  middleware(new NextRequest("http://x/api/run", { method, headers: { "cf-connecting-ip": "5.5.5.5", ...headers } }));
const forwarded = (res: Response, name: string) => res.headers.get(`x-middleware-request-${name}`);

beforeEach(() => {
  process.env.SUPABASE_URL = "http://sb";
  process.env.SUPABASE_ANON_KEY = "anon";
  mockAuth.getUser.mockReset();
  mockAuth.signInAnonymously.mockReset();
  mockAuth.signInAnonymously.mockResolvedValue({ data: { user: USER } });
});

describe("visitor sessions", () => {
  it("passes a returning visitor's id on and drops one a client made up", async () => {
    mockAuth.getUser.mockResolvedValue({ data: { user: USER }, error: null });
    const res = await call("GET", { "x-vid": "spoofed" });
    expect(forwarded(res, "x-vid")).toBe(USER.id);
    expect(forwarded(res, "x-client-ip")).toBe("5.5.5.5");
  });

  it("does not sign anyone in for a read and strips a made-up id", async () => {
    mockAuth.getUser.mockResolvedValue({ data: { user: null }, error: { name: "AuthSessionMissingError", status: 400 } });
    const res = await call("GET", { "x-vid": "spoofed" });
    expect(res.status).toBe(200);
    expect(mockAuth.signInAnonymously).not.toHaveBeenCalled();
    expect(forwarded(res, "x-vid")).toBeNull();
  });

  it("signs a new visitor in on the first write", async () => {
    mockAuth.getUser.mockResolvedValue({ data: { user: null }, error: { name: "AuthSessionMissingError", status: 400 } });
    const res = await call("POST");
    expect(mockAuth.signInAnonymously).toHaveBeenCalledTimes(1);
    expect(forwarded(res, "x-vid")).toBe(USER.id);
  });

  it("replaces a rejected session but keeps the visitor when the auth service is down", async () => {
    mockAuth.getUser.mockResolvedValueOnce({ data: { user: null }, error: { name: "AuthApiError", status: 403 } });
    expect(forwarded(await call("POST"), "x-vid")).toBe(USER.id);
    mockAuth.signInAnonymously.mockClear();
    mockAuth.getUser.mockResolvedValueOnce({ data: { user: null }, error: { name: "AuthRetryableFetchError", status: 0 } });
    const down = await call("POST");
    expect(down.status).toBe(503);
    expect(mockAuth.signInAnonymously).not.toHaveBeenCalled();
  });

  it("limits how many visitors one address can create in an hour", async () => {
    mockAuth.getUser.mockResolvedValue({ data: { user: null }, error: { name: "AuthSessionMissingError", status: 400 } });
    const codes: number[] = [];
    for (let i = 0; i < 32; i++) codes.push((await call("POST", { "cf-connecting-ip": "6.6.6.6" })).status);
    expect(codes.filter((c) => c === 200)).toHaveLength(30);
    expect(codes.slice(30)).toEqual([429, 429]);
  });
});
