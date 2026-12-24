// A stand-in for the customer's ERP, spoken to over real HTTP. It has no idempotency header,
// so anything that must happen once has to be arranged by the caller.
import { createServer, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";

export type Behaviour = "ok" | "slowAfterCommit" | "rateLimited";
export type Invoice = { number: string; externalRef: string; amount: number };
type Book = { invoices: Invoice[]; behaviour: Record<string, Behaviour>; firstSeen: Map<string, number> };

export type Erp = {
  url(book: string): string;
  open(book: string, behaviour: Record<string, Behaviour>): void;
  invoices(book: string): Invoice[];
  forget(book?: string): void;
  close(): void;
};

export const RATE_WINDOW_MS = 900;

export async function startErp({ slowMs }: { slowMs: number }): Promise<Erp> {
  const books = new Map<string, Book>();
  const timers = new Set<NodeJS.Timeout>();
  const send = (res: ServerResponse, status: number, body: unknown, headers: Record<string, string> = {}) => {
    res.writeHead(status, { "content-type": "application/json", ...headers });
    res.end(JSON.stringify(body));
  };

  const server = createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://erp");
    const book = books.get(url.pathname.split("/")[1]);
    if (!book) return send(res, 404, { error: "unknown ledger" });
    if (req.method === "GET") {
      const ref = url.searchParams.get("externalRef");
      return send(res, 200, { invoices: book.invoices.filter((i) => i.externalRef === ref) });
    }
    let raw = "";
    for await (const chunk of req) raw += chunk;
    const { externalRef, amount, taxId } = JSON.parse(raw);
    const behaviour = book.behaviour[externalRef] ?? "ok";
    const seen = book.firstSeen.get(externalRef);
    if (seen === undefined) book.firstSeen.set(externalRef, Date.now());
    if (behaviour === "rateLimited" && Date.now() - (seen ?? Date.now()) < RATE_WINDOW_MS)
      return send(res, 429, { error: "Too many requests" }, { "retry-after": "1" });
    if (!taxId) return send(res, 422, { error: "Customer has no tax ID" });
    const invoice = { number: `INV-${5001 + book.invoices.length}`, externalRef, amount };
    book.invoices.push(invoice);
    if (behaviour === "slowAfterCommit" && seen === undefined) {
      const t = setTimeout(() => { timers.delete(t); send(res, 201, invoice); }, slowMs);
      timers.add(t);
      return;
    }
    send(res, 201, invoice);
  });
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
  const port = (server.address() as AddressInfo).port;

  return {
    url: (book) => `http://127.0.0.1:${port}/${book}`,
    open: (name, behaviour) => void books.set(name, { invoices: [], behaviour, firstSeen: new Map() }),
    invoices: (name) => books.get(name)?.invoices ?? [],
    forget: (name) => (name ? void books.delete(name) : books.clear()),
    close: () => {
      timers.forEach(clearTimeout);
      server.closeAllConnections();
      server.close();
    },
  };
}
