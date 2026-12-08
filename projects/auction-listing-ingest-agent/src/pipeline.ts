import { dedupe, mapAll, Merged } from "./canon";
import { BASELINE_MAPPING, FEEDS, baselineRecords, serialize } from "./data";
import { parseFeed, leafPaths, getPath } from "./feed";
import { Ask, heal } from "./heal";
import { FeedId, Listing, Mapping, Proposal, Quarantined, RawRecord } from "./types";

export interface IngestReport {
  feed: FeedId; published: boolean; total: number; valid: number; quarantined: Quarantined[];
  missingPaths: string[]; newFields: string[]; verdict: "ok" | "broken"; message: string;
}

interface FeedState {
  mapping: Mapping; version: number; status: "healthy" | "broken";
  listings: Listing[]; pending?: RawRecord[]; report?: IngestReport;
}

export interface AuditEntry { at: string; feed: FeedId; action: string; detail: string }

export class Pipeline {
  feeds = new Map<FeedId, FeedState>();
  proposals = new Map<string, Proposal>();
  audit: AuditEntry[] = [];
  private seq = 0;
  touched = Date.now();

  constructor() {
    for (const f of FEEDS) {
      this.feeds.set(f, { mapping: structuredClone(BASELINE_MAPPING[f]), version: 1, status: "healthy", listings: [] });
      this.ingest(f, serialize(f, baselineRecords(f)));
    }
    this.audit = [];
  }

  private log(feed: FeedId, action: string, detail: string) {
    this.audit.unshift({ at: new Date().toISOString().slice(11, 19), feed, action, detail });
    this.audit.length = Math.min(this.audit.length, 40);
  }

  ingest(feed: FeedId, text: string): IngestReport {
    const st = this.feeds.get(feed)!;
    const records = parseFeed(feed, text);
    const { listings, quarantine } = mapAll(feed, records, st.mapping);
    const leaves = leafPaths(records);
    const mapped = Object.values(st.mapping).map((f) => f.path);
    const missingPaths = mapped.filter((p) => !records.some((r) => getPath(r, p) !== undefined));
    const newFields = leaves.filter((l) => !mapped.includes(l));
    const bad = quarantine.length / Math.max(records.length, 1);
    const broken = bad > 0.25 || records.length === 0;
    const report: IngestReport = {
      feed, published: !broken, total: records.length, valid: listings.length, quarantined: quarantine.slice(0, 4),
      missingPaths, newFields, verdict: broken ? "broken" : "ok",
      message: broken
        ? `${quarantine.length} of ${records.length} records fail validation. The last good data stays published.`
        : `Published ${listings.length} of ${records.length} records${quarantine.length ? `, ${quarantine.length} quarantined` : ""}.`,
    };
    if (broken) { st.status = "broken"; st.pending = records; }
    else { st.status = "healthy"; st.listings = listings; st.pending = undefined; }
    st.report = report;
    this.log(feed, broken ? "halted" : "ingested", report.message);
    this.touched = Date.now();
    return report;
  }

  others(feed: FeedId): Listing[] {
    return FEEDS.filter((f) => f !== feed).flatMap((f) => this.feeds.get(f)!.listings);
  }

  async heal(feed: FeedId, ask?: Ask): Promise<Proposal> {
    const st = this.feeds.get(feed)!;
    if (!st.pending) throw new Error("nothing to heal: this feed is healthy");
    const out = await heal({ records: st.pending, current: st.mapping, others: this.others(feed), ask });
    const p: Proposal = { id: `p${++this.seq}`, feed, ...out };
    this.proposals.set(p.id, p);
    this.log(feed, "proposed", `${p.status}: ${p.fields.filter((f) => f.evidence !== "retained").length} field change(s)`);
    return p;
  }

  decide(id: string, approve: boolean): { proposal: Proposal; report?: IngestReport } {
    const p = this.proposals.get(id);
    if (!p) throw new Error("unknown proposal");
    if (p.decided) throw new Error("already decided");
    p.decided = approve ? "approved" : "rejected";
    if (!approve) { this.log(p.feed, "rejected", `proposal ${id} rejected by reviewer`); return { proposal: p }; }
    if (p.status === "abstain") throw new Error("an abstained proposal cannot be applied");
    const st = this.feeds.get(p.feed)!;
    st.mapping = p.mapping; st.version += 1;
    this.log(p.feed, "approved", `mapping v${st.version} applied`);
    const records = st.pending!;
    const { listings, quarantine } = mapAll(p.feed, records, st.mapping);
    st.listings = listings; st.status = "healthy"; st.pending = undefined;
    const report: IngestReport = {
      feed: p.feed, published: true, total: records.length, valid: listings.length, quarantined: quarantine.slice(0, 4),
      missingPaths: [], newFields: [], verdict: "ok", message: `Re-ingested with mapping v${st.version}: published ${listings.length} of ${records.length} records.`,
    };
    st.report = report;
    this.log(p.feed, "re-ingested", report.message);
    return { proposal: p, report };
  }

  catalog(): Merged[] {
    return dedupe(FEEDS.flatMap((f) => this.feeds.get(f)!.listings));
  }

  summary() {
    return FEEDS.map((f) => {
      const s = this.feeds.get(f)!;
      return { feed: f, status: s.status, version: s.version, listings: s.listings.length, report: s.report ?? null };
    });
  }
}
