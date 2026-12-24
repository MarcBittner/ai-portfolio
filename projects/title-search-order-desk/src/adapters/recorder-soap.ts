import { XMLParser } from "fast-xml-parser";

export const RECORDER_CONTRACT = "SOAP 1.1, asynchronous: submit returns a ticket, the index arrives by callback";

const parser = new XMLParser({
  removeNSPrefix: true,
  ignoreAttributes: false,
  attributeNamePrefix: "",
  parseTagValue: false,
  parseAttributeValue: false,
  isArray: (name) => name === "Instrument",
});

const esc = (s: string) => s.replace(/[<>&"]/g, (c) => `&#${c.charCodeAt(0)};`);

export function searchEnvelope(parcel: string, county: string, correlationId: string): string {
  return `<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:rec="urn:county:recorder">
  <soapenv:Body>
    <rec:IndexSearch>
      <rec:County>${esc(county)}</rec:County>
      <rec:Parcel>${esc(parcel)}</rec:Parcel>
      <rec:ReplyCorrelation>${esc(correlationId)}</rec:ReplyCorrelation>
    </rec:IndexSearch>
  </soapenv:Body>
</soapenv:Envelope>`;
}

function body(xml: string): any {
  const doc = parser.parse(xml);
  const b = doc?.Envelope?.Body;
  if (!b) throw new Error("not a SOAP envelope");
  if (b.Fault) throw new Error(`SOAP fault: ${b.Fault.faultstring}`);
  return b;
}

export function readTicket(xml: string): string {
  const ticket = body(xml).IndexSearchResponse?.Ticket;
  if (!ticket) throw new Error("SOAP response has no ticket");
  return String(ticket);
}

export function readCorrelation(xml: string): string {
  return String(body(xml).IndexResult?.ReplyCorrelation ?? "");
}

/** "06/14/2019" to "2019-06-14"; anything else is passed through for the schema to refuse. */
const isoDate = (s: unknown) => String(s ?? "").replace(/^(\d{2})\/(\d{2})\/(\d{4})$/, "$3-$1-$2");

const toCents = (s: unknown) => {
  const raw = String(s ?? "").replace(/[$,]/g, "");
  return /^\d+(\.\d{2})?$/.test(raw) ? Math.round(Number(raw) * 100) : raw;
};

const TYPES: Record<string, string> = { WD: "DEED", MTG: "MORTGAGE", REL: "RELEASE" };

export function normalizeRecorder(xml: string): unknown {
  const r = body(xml).IndexResult;
  return {
    parcel: String(r?.Parcel ?? ""),
    owner: String(r?.OwnerOfRecord ?? ""),
    instruments: (r?.Instruments?.Instrument ?? []).map((i: any) => ({
      number: String(i.number ?? ""),
      type: TYPES[i.code] ?? String(i.code ?? ""),
      recorded: isoDate(i.RecordedOn),
      party: String(i.Party ?? ""),
      amountCents: toCents(i.Consideration),
      releases: String(i.Releases ?? ""),
    })),
  };
}
