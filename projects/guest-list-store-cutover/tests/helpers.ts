import pg from "pg";
import type { ChangeEvent, Dataset, Party } from "../src/shared/types.ts";

const baseUrl = process.env.DATABASE_URL ?? "postgres://postgres@127.0.0.1:5432/postgres";

/** A schema of its own, so test files cannot see each other's rows. */
export async function testUrl(schema: string): Promise<string> {
  const client = new pg.Client({ connectionString: baseUrl });
  await client.connect();
  await client.query(`DROP SCHEMA IF EXISTS ${schema} CASCADE; CREATE SCHEMA ${schema}`);
  await client.end();
  const url = new URL(baseUrl);
  url.searchParams.set("options", `-c search_path=${schema}`);
  return url.toString();
}

export const party = (rsvp: Party["rsvp"], seats: number, name = "Okafor"): Party => ({ name, rsvp, seats, meal: "Fish" });
export const at = (minute: number): string => `2027-05-01T10:${String(minute).padStart(2, "0")}:00.000000Z`;

export const ev = (
  id: string, minute: number, before: Party | null, after: Party | null, wedding = "w", who = "p",
): ChangeEvent => ({
  id, wedding, party: who, op: after ? "set" : "delete", updateTime: at(minute), before, after, direct: false,
});

export const oneParty = (doc: Party | null, minute: number, events: ChangeEvent[]): Dataset => ({
  asOf: "2027-05-03",
  weddings: [{
    id: "w", couple: "A & B", date: "2027-06-19", phones: [],
    parties: doc ? [{ id: "p", updateTime: at(minute), party: doc }] : [],
  }],
  events,
});
