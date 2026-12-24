import { buildSchema, graphql } from "graphql";
import type { IncomingMessage, ServerResponse } from "node:http";
import type { Scenario } from "./types.ts";

/** Stand-ins for the outside systems, served by this process under /vendors. All data is invented. */
export interface Case {
  parcel: string;
  county: string;
  seller: string;
  scenario: Scenario;
}

export const cases = new Map<string, Case>();
const taxCalls = new Map<string, number>();
const sends = new Map<string, number>();

export function forget(): void {
  cases.clear();
  taxCalls.clear();
  sends.clear();
}

function instrument(number: string, code: string, on: string, party: string, amount: string, releases = ""): string {
  return `<Instrument number="${number}" code="${code}"><RecordedOn>${on}</RecordedOn><Party>${party}</Party><Consideration>${amount}</Consideration><Releases>${releases}</Releases></Instrument>`;
}

export function recorderResult(c: Case, correlationId: string, send: number): string {
  const list = [
    instrument("2014-018223", "WD", "05/02/2014", c.seller, "$212,000.00"),
    instrument("2014-018224", "MTG", "05/02/2014", "Lakeshore Savings Bank", "$169,600.00"),
  ];
  if (c.scenario !== "open-mortgage") {
    list.push(instrument("2020-044107", "REL", "11/19/2020", "Lakeshore Savings Bank", "$0.00", "2014-018224"));
  }
  if (c.scenario === "bad-payload" && send === 1) {
    list.push(instrument("2022-000913", "QCD", "13/40/2022", c.seller, "TEN DOLLARS"));
  }
  return `<?xml version="1.0"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <IndexResult xmlns="urn:county:recorder">
      <ReplyCorrelation>${correlationId}</ReplyCorrelation>
      <Parcel>${c.parcel}</Parcel>
      <OwnerOfRecord>${c.seller}</OwnerOfRecord>
      <Instruments>${list.join("")}</Instruments>
    </IndexResult>
  </soap:Body>
</soap:Envelope>`;
}

const courts = buildSchema(`
  type Filing { kind: String! docketNo: String! creditor: String! amountDollars: Float! filedDate: String! }
  type Party { name: String! filings: [Filing!]! }
  type Query { party(name: String!): Party! }
`);

export async function readBody(req: IncomingMessage, limit = 20_000): Promise<string> {
  let body = "";
  for await (const chunk of req) {
    body += chunk;
    if (body.length > limit) throw new Error("request too large");
  }
  return body;
}

function send(res: ServerResponse, code: number, type: string, body: string): void {
  res.writeHead(code, { "content-type": type });
  res.end(body);
}

export async function handleVendor(req: IncomingMessage, res: ServerResponse, url: URL, self: string): Promise<boolean> {
  const orderId = String(req.headers["x-order"] ?? "");
  const c = cases.get(orderId);
  if (!url.pathname.startsWith("/vendors/")) return false;
  if (!c) return send(res, 404, "text/plain", "unknown order"), true;

  if (url.pathname === "/vendors/recorder" && req.method === "POST") {
    const xml = await readBody(req);
    const correlationId = /ReplyCorrelation>([\w-]+)</.exec(xml)?.[1] ?? "";
    send(res, 200, "text/xml", `<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body><IndexSearchResponse><Ticket>REC-${correlationId.slice(-6).toUpperCase()}</Ticket></IndexSearchResponse></soap:Body></soap:Envelope>`);
    const n = (sends.get(orderId) ?? 0) + 1;
    sends.set(orderId, n);
    if (c.scenario === "silent-recorder" && n === 1) return true;
    const result = recorderResult(c, correlationId, n);
    const post = () =>
      fetch(`${self}/callbacks/recorder`, { method: "POST", headers: { "content-type": "text/xml" }, body: result }).catch(() => {});
    setTimeout(async () => {
      await post();
      if (c.scenario === "duplicate-callback") await post();
    }, 2500);
    return true;
  }

  if (url.pathname === "/vendors/tax" && req.method === "GET") {
    const n = (taxCalls.get(orderId) ?? 0) + 1;
    taxCalls.set(orderId, n);
    if (c.scenario === "slow-tax" && n < 3) return send(res, 503, "application/json", '{"error":"county is posting payments"}'), true;
    const year = (y: number, paid: string) => ({ tax_year: String(y), amount_billed: "3418.50", amount_paid: paid });
    send(res, 200, "application/json", JSON.stringify({
      parcel_number: c.parcel,
      tax_years: [year(2025, "3418.50"), year(2026, c.scenario === "open-mortgage" ? "1709.25" : "3418.50")],
    }));
    return true;
  }

  if (url.pathname === "/vendors/courts" && req.method === "POST") {
    const { query, variables } = JSON.parse(await readBody(req));
    const filings = c.scenario === "open-mortgage"
      ? [{ kind: "JUDGMENT", docketNo: "CV-2024-1187", creditor: "Harbor Supply Co", amountDollars: 8240.75, filedDate: "2024-08-12" }]
      : [];
    const out = await graphql({
      schema: courts,
      source: query,
      variableValues: variables,
      rootValue: { party: ({ name }: { name: string }) => ({ name, filings }) },
    });
    send(res, 200, "application/json", JSON.stringify(out));
    return true;
  }

  if (url.pathname === "/vendors/lender" && req.method === "POST") {
    if (c.scenario === "lender-rejects") return send(res, 422, "application/json", '{"error":"loan file was withdrawn"}'), true;
    send(res, 200, "application/json", '{"accepted":true}');
    return true;
  }
  send(res, 404, "text/plain", "no such vendor endpoint");
  return true;
}
