import { Injectable } from "@nestjs/common";
import { Prisma } from "@prisma/client";
import { AuditService } from "./audit.service";
import { CONTRACTS, Delivery, Feed, checkDelivery } from "./domain/contract";
import { Scenario, deliveries } from "./domain/platform";
import { User } from "./domain/policy";
import { PrismaService } from "./prisma.service";

const FEEDS: Feed[] = ["claims", "remittances"];

@Injectable()
export class FeedsService {
  constructor(
    private readonly db: PrismaService,
    private readonly audit: AuditService,
  ) {}

  receive(scenario: Scenario, user: User | null) {
    return this.audit.write(async (tx) => {
      const run = await tx.batch.count({ where: { feed: "claims", accepted: true } });
      const results: { feed: Feed; accepted: boolean; problems: string[] }[] = [];
      for (const delivery of deliveries(scenario, run, new Date())) {
        results.push(await this.load(tx, delivery, user));
      }
      return results;
    });
  }

  // A delivery loads whole or not at all, so the screen never mixes two extracts.
  private async load(tx: Prisma.TransactionClient, d: Delivery, user: User | null) {
    const known = new Set((await tx.claim.findMany({ select: { claimNo: true } })).map((c) => c.claimNo));
    const problems = checkDelivery(d, new Date(), known);
    const accepted = problems.length === 0;
    const batch = await tx.batch.create({
      data: { feed: d.feed, asOf: d.asOf, accepted, rowCount: d.rows.length, controlTotalCents: d.declaredTotalCents, problems },
    });
    if (accepted) {
      for (const row of d.rows as Record<string, any>[]) {
        if (d.feed === "claims") {
          const source = {
            facility: row.facility,
            payer: row.payer,
            serviceDate: new Date(row.service_date),
            filingDeadline: new Date(row.filing_deadline),
            billedCents: row.billed_cents,
            expectedCents: row.expected_cents,
            batchId: batch.id,
          };
          await tx.claim.upsert({ where: { claimNo: row.claim_no }, create: { claimNo: row.claim_no, ...source }, update: source });
        } else {
          const source = {
            claimNo: row.claim_no,
            paidCents: row.paid_cents,
            reasonCode: row.reason_code,
            postedOn: new Date(row.posted_on),
            batchId: batch.id,
          };
          await tx.remit.upsert({ where: { remitNo: row.remit_no }, create: { remitNo: row.remit_no, ...source }, update: source });
        }
      }
    }
    const summary = accepted ? `Loaded ${d.rows.length} rows (batch ${batch.id}).` : `Refused batch ${batch.id}: ${problems.join(" ")}`;
    await this.audit.record(tx, user, accepted ? "delivery_accepted" : "delivery_refused", `${d.feed}: ${summary}`);
    return { feed: d.feed, accepted, problems };
  }

  async status(client: Prisma.TransactionClient = this.db) {
    const now = Date.now();
    return Promise.all(
      FEEDS.map(async (feed) => {
        const latest = await client.batch.findFirst({ where: { feed }, orderBy: { id: "desc" } });
        const good = await client.batch.findFirst({ where: { feed, accepted: true }, orderBy: { id: "desc" } });
        const contract = CONTRACTS[feed];
        const ageHours = good ? (now - good.asOf.getTime()) / 3_600_000 : null;
        return {
          feed,
          refreshHours: contract.refreshHours,
          columns: contract.columns,
          totalColumn: contract.totalColumn,
          asOf: good?.asOf ?? null,
          ageHours,
          fresh: ageHours !== null && ageHours <= contract.refreshHours,
          refused: latest && !latest.accepted ? (latest.problems as string[]) : null,
        };
      }),
    );
  }

  history() {
    return this.db.batch.findMany({ orderBy: { id: "desc" }, take: 20 });
  }
}
