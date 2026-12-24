import { describe, expect, it } from "vitest";
import type { ExecuteContext, HttpRequest, HttpResponse } from "../src/contract.js";
import { ErpCreateInvoice, HARDENED, MemoryClaims, type Settings } from "../src/node.js";

// An ERP that answers from a script: each entry is a status, or "silent" for no answer.
type Step = number | "silent";
function harness(posts: Step[], lookups: Step[] = [], settings: Settings = HARDENED) {
  const written: string[] = [];
  const calls: string[] = [];
  const node = new ErpCreateInvoice(new MemoryClaims(), "http://erp", 10);
  const httpRequest = async ({ method }: HttpRequest): Promise<HttpResponse> => {
    calls.push(method);
    const step = (method === "POST" ? posts : lookups).shift() ?? (method === "POST" ? 201 : 200);
    // Every create that is not refused outright writes the invoice, whatever it then answers.
    if (method === "POST" && (step === "silent" || step === 201 || step >= 500)) written.push(`INV-${written.length + 1}`);
    if (step === "silent") throw new Error("timeout");
    const body = method === "GET"
      ? step === 200 ? { invoices: written.map((number) => ({ number })) } : { error: "Unavailable" }
      : step === 201 ? { number: written.at(-1) } : { error: "Server error" };
    return { statusCode: step, headers: {}, body };
  };
  const run = async () => {
    const context: ExecuteContext & { node: ErpCreateInvoice } = {
      node, helpers: { httpRequest }, logger: { info: () => {} },
      getInputData: () => [{ json: { orderId: "SO-1", customer: "C-1", amount: 10, taxId: "X" } }],
      getNodeParameter: (name) => settings[name as keyof Settings],
    };
    const [[{ json }]] = await node.execute.call(context);
    return json;
  };
  return { run, written, calls };
}

describe("answers that leave the outcome unknown", () => {
  it("looks the order up after a 500, instead of creating it again", async () => {
    const h = harness([500]);
    expect((await h.run()).status).toBe("created");
    expect(h.written).toHaveLength(1);
  });

  it("does not create while the lookup itself fails", async () => {
    const h = harness(["silent"], [503, "silent", 503]);
    expect((await h.run()).status).toBe("parked");
    expect(h.calls.filter((c) => c === "POST")).toHaveLength(1);
  });

  it("finishes a parked unknown order on replay by looking it up", async () => {
    const h = harness(["silent"], [503, 503, 503]);
    await h.run();
    expect((await h.run()).status).toBe("created");
    expect(h.written).toHaveLength(1);
  });

  it("keeps an unknown order closed to a node that would not look first", async () => {
    const h = harness(["silent", "silent", "silent"], [], { ...HARDENED, onTimeout: "retry" });
    await h.run();
    expect((await h.run()).status).toBe("skipped");
    expect(h.written).toHaveLength(3);
  });
});
