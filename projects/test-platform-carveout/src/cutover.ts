import Database from "better-sqlite3";

export type Publish = "outbox" | "direct";
export interface Faults { serviceDown: boolean; deliverTwice: boolean; publish: Publish }

const SEVERITIES = ["low", "medium", "high", "critical"];
const TITLES = ["Checkout button does nothing", "Card form rejects a valid postcode", "Video stops on rotate", "Login loops after password reset", "Total shows the wrong currency"];

export function createCutover() {
  const monolith = new Database(":memory:");
  const service = new Database(":memory:");
  monolith.exec("CREATE TABLE bugs(id INTEGER PRIMARY KEY, severity TEXT, title TEXT); CREATE TABLE outbox(id INTEGER PRIMARY KEY, payload TEXT, sent INTEGER DEFAULT 0)");
  service.exec("CREATE TABLE bugs(id INTEGER PRIMARY KEY, severity TEXT, title TEXT); CREATE TABLE seen(event_id INTEGER PRIMARY KEY)");
  const faults: Faults = { serviceDown: false, deliverTwice: false, publish: "outbox" };
  const tally = { lost: 0, duplicatesIgnored: 0 };
  let readsFrom: "monolith" | "bug service" = "monolith";

  const apply = service.transaction((eventId: number, bug: { id: number; severity: string; title: string }) => {
    if (service.prepare("INSERT OR IGNORE INTO seen(event_id) VALUES (?)").run(eventId).changes === 0) {
      tally.duplicatesIgnored++;
      return;
    }
    service.prepare("INSERT INTO bugs(id, severity, title) VALUES (?, ?, ?)").run(bug.id, bug.severity, bug.title);
  });

  const file = monolith.transaction(() => {
    const n = (monolith.prepare("SELECT COUNT(*) AS n FROM bugs").get() as { n: number }).n;
    const bug = { id: n + 1, severity: SEVERITIES[n % 4]!, title: TITLES[n % TITLES.length]! };
    monolith.prepare("INSERT INTO bugs(id, severity, title) VALUES (?, ?, ?)").run(bug.id, bug.severity, bug.title);
    if (faults.publish === "outbox") monolith.prepare("INSERT INTO outbox(payload) VALUES (?)").run(JSON.stringify(bug));
    return bug;
  });

  const count = (db: Database.Database, sql: string) => (db.prepare(sql).get() as { n: number }).n;

  function parity() {
    const rows = (db: Database.Database) => db.prepare("SELECT id, severity, title FROM bugs ORDER BY id").all() as { id: number; severity: string; title: string }[];
    const there = new Map(rows(service).map((r) => [r.id, JSON.stringify(r)]));
    const missing = rows(monolith).filter((r) => there.get(r.id) !== JSON.stringify(r)).map((r) => r.id);
    return { missing, waiting: count(monolith, "SELECT COUNT(*) AS n FROM outbox WHERE sent = 0") };
  }

  return {
    faults,
    state() {
      return { ...faults, ...tally, readsFrom, ...parity(), monolithRows: count(monolith, "SELECT COUNT(*) AS n FROM bugs"), serviceRows: count(service, "SELECT COUNT(*) AS n FROM bugs") };
    },
    fileBugs(howMany = 10) {
      const total = count(monolith, "SELECT COUNT(*) AS n FROM bugs");
      for (let i = 0; i < Math.min(howMany, 500 - total); i++) {
        const bug = file();
        if (faults.publish === "direct") {
          if (faults.serviceDown) tally.lost++;
          else apply(bug.id, bug);
        }
      }
    },
    relay(): string {
      if (faults.serviceDown) return "Bug service is down. Events stay in the outbox.";
      const events = monolith.prepare("SELECT id, payload FROM outbox WHERE sent = 0 ORDER BY id").all() as { id: number; payload: string }[];
      for (const e of events) {
        for (let i = 0; i < (faults.deliverTwice ? 2 : 1); i++) apply(e.id, JSON.parse(e.payload));
        monolith.prepare("UPDATE outbox SET sent = 1 WHERE id = ?").run(e.id);
      }
      return `Relayed ${events.length} events.`;
    },
    switchReads(): { switched: boolean; message: string } {
      const { missing, waiting } = parity();
      if (!count(monolith, "SELECT COUNT(*) AS n FROM bugs")) return { switched: false, message: "Refused: no traffic yet, so parity proves nothing. File bug reports first." };
      if (missing.length || waiting)
        return { switched: false, message: `Refused: ${missing.length} bug reports missing or different in the new service, ${waiting} events waiting.` };
      readsFrom = "bug service";
      return { switched: true, message: "Reads now come from the bug service. Both copies match." };
    },
  };
}

export type Cutover = ReturnType<typeof createCutover>;
