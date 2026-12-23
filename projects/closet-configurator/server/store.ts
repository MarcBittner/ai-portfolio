import { CATALOGS, Design, SectionKind } from "../shared/catalog.js";
import { price, problems, quote } from "../shared/engine.js";

export interface Dealer { id: string; name: string; region: "California" | "Germany" | "Texas"; markup: number; live: string }
export interface Homeowner { name: string; email: string; address: string }
export interface Saved { id: string; dealerId: string; homeowner: Homeowner | null; room: string; design: Design; pinned: string | null }

export class Refused extends Error {
  constructor(public status: number, message: string) { super(message); }
}

function design(wallWidth: number, depth: number, ...sections: [SectionKind, number][]): Design {
  return { wallWidth, height: 96, depth, sections: sections.map(([kind, width]) => ({ kind, width })) };
}

const owner = (name: string, address: string): Homeowner => ({
  name, address, email: `${name.toLowerCase().replace(/[^a-z]+/g, ".")}@example.com`,
});

function seed() {
  const dealers: Dealer[] = [
    { id: "harbor", name: "Harbor Storage", region: "California", markup: 0.35, live: "2026.1" },
    { id: "lindenhof", name: "Lindenhof Interiors", region: "Germany", markup: 0.42, live: "2026.1" },
    { id: "mesa", name: "Mesa Organizing", region: "Texas", markup: 0.3, live: "2026.1" },
  ];
  const rows: [string, string, string, string, Design][] = [
    ["harbor", "Dana Rivera", "14 Alder Ct", "Primary closet", design(120, 24, ["double-hang", 30], ["drawers", 24], ["shelves", 24], ["long-hang", 30])],
    ["harbor", "Sam Okafor", "8 Bay St", "Hall closet", design(72, 24, ["shelves", 34], ["long-hang", 30])],
    ["harbor", "Priya Nair", "231 Crest Ave", "Guest room", design(96, 24, ["double-hang", 36], ["drawers", 24], ["shoes", 24])],
    ["lindenhof", "Jonas Weber", "Lindenweg 3", "Dressing room", design(144, 24, ["long-hang", 36], ["drawers", 30], ["shelves", 30], ["double-hang", 36])],
    ["lindenhof", "Lea Hoffmann", "Ahornstr. 12", "Bedroom", design(96, 24, ["double-hang", 30], ["shelves", 24], ["shoes", 30])],
    ["mesa", "Chris Delgado", "902 Juniper Rd", "Kids closet", design(96, 24, ["double-hang", 30], ["drawers", 24], ["shelves", 30])],
    ["mesa", "Morgan Lee", "47 Sage Loop", "Pantry wall", design(84, 16, ["shelves", 24], ["shelves", 24], ["drawers", 24])],
  ];
  return {
    dealers,
    designs: rows.map(([dealerId, name, address, room, d], i): Saved => ({
      id: `D-${101 + i}`, dealerId, homeowner: owner(name, address), room, design: d, pinned: null,
    })),
    audit: [] as string[],
  };
}

export class Store {
  private data = seed();
  reset() { this.data = seed(); }

  get dealers() { return this.data.dealers; }
  get audit() { return this.data.audit; }

  dealer(id: string): Dealer {
    const found = this.data.dealers.find((d) => d.id === id);
    if (!found) throw new Refused(404, "unknown dealer");
    return found;
  }

  private log(line: string) {
    this.data.audit.unshift(`${new Date().toISOString().slice(0, 19).replace("T", " ")} UTC  ${line}`);
    this.data.audit.length = Math.min(this.data.audit.length, 50);
  }

  /** Scoped by dealer: another dealer's design id reads as not found. */
  design(dealerId: string, id: string): Saved {
    const found = this.data.designs.find((s) => s.id === id && s.dealerId === dealerId);
    if (!found) throw new Refused(404, "no such design for this dealer");
    return found;
  }

  designs(dealerId: string) {
    const dealer = this.dealer(dealerId);
    return this.data.designs.filter((s) => s.dealerId === dealerId).map((s) => ({
      ...s, quote: quote(s.design, CATALOGS[s.pinned ?? dealer.live], dealer.markup),
    }));
  }

  save(dealerId: string, d: Design, name: string, room: string): Saved {
    const dealer = this.dealer(dealerId);
    const bad = problems(d, CATALOGS[dealer.live]);
    if (bad.length) throw new Refused(422, bad[0].message);
    if (this.data.designs.length >= 40) throw new Refused(409, "Sample data is full. Press Reset sample data.");
    const saved: Saved = {
      id: `D-${101 + this.data.designs.length}`, dealerId, design: d, pinned: null,
      room: room.slice(0, 40) || "Closet",
      homeowner: owner(name.slice(0, 40) || "New Homeowner", "not given"),
    };
    this.data.designs.push(saved);
    this.log(`${saved.id} saved for ${dealer.name}`);
    return saved;
  }

  releaseCheck(candidate: string) {
    const next = CATALOGS[candidate];
    if (!next) throw new Refused(404, "unknown catalog version");
    return this.data.dealers.map((dealer) => {
      const rows = this.data.designs.filter((s) => s.dealerId === dealer.id).map((s) => {
        const now = CATALOGS[s.pinned ?? dealer.live];
        const after = s.pinned ? now : next;
        const before = price(s.design, now, dealer.markup);
        const then = price(s.design, after, dealer.markup);
        return {
          id: s.id, room: s.room, pinned: s.pinned, before, after: then,
          breaks: problems(s.design, after).map((p) => p.message),
        };
      });
      return { dealer, rows, blocked: rows.filter((r) => r.breaks.length).length, published: dealer.live === candidate };
    });
  }

  pin(dealerId: string, id: string) {
    const saved = this.design(dealerId, id);
    saved.pinned = this.dealer(dealerId).live;
    this.log(`${id} pinned to catalog ${saved.pinned}`);
  }

  publish(dealerId: string, candidate: string) {
    const report = this.releaseCheck(candidate).find((r) => r.dealer.id === dealerId);
    if (!report) throw new Refused(404, "unknown dealer");
    if (report.published) throw new Refused(409, "Already live for this dealer.");
    if (report.blocked) {
      throw new Refused(409, `Blocked: ${report.blocked} saved design(s) would stop working. Pin or fix them first.`);
    }
    report.dealer.live = candidate;
    this.log(`Catalog ${candidate} published to ${report.dealer.name}`);
  }

  homeowners() {
    return this.data.designs.map((s) => ({ id: s.id, dealer: this.dealer(s.dealerId), room: s.room, homeowner: s.homeowner }));
  }

  exportData(dealerId: string, id: string) {
    const s = this.design(dealerId, id);
    this.log(`Data export for ${id}`);
    return { exportedAt: new Date().toISOString(), dealer: this.dealer(dealerId).name, record: s };
  }

  erase(dealerId: string, id: string) {
    const s = this.design(dealerId, id);
    if (!s.homeowner) throw new Refused(409, "Already erased.");
    s.homeowner = null;
    this.log(`Personal data erased for ${id}; design and price kept`);
  }
}
