import { ForbiddenException, Injectable, NotFoundException } from "@nestjs/common";
import { Prisma } from "@prisma/client";
import { AuditService } from "./audit.service";
import { ClaimsService } from "./claims.service";
import { sha256 } from "./domain/audit";
import { dollars } from "./domain/contract";
import { User, refusal } from "./domain/policy";
import { FeedsService } from "./feeds.service";
import { PrismaService } from "./prisma.service";

@Injectable()
export class CertifyService {
  constructor(
    private readonly db: PrismaService,
    private readonly audit: AuditService,
    private readonly claims: ClaimsService,
    private readonly feeds: FeedsService,
  ) {}

  async checks(client: Prisma.TransactionClient = this.db) {
    const feeds = await this.feeds.status(client);
    const claims = await this.claims.list(client);
    const pending = claims.filter((c) => c.followUp === "writeoff_pending");
    return [
      ...feeds.map((f) => ({
        name: `The latest ${f.feed} delivery was accepted`,
        ok: f.asOf !== null && !f.refused,
        detail: f.refused?.join(" ") ?? "",
      })),
      ...feeds.map((f) => ({
        name: `${f.feed} data is within its ${f.refreshHours} hour refresh window`,
        ok: f.fresh,
        detail: f.ageHours === null ? "Nothing loaded." : `${Math.max(0, Math.round(f.ageHours))} hours old.`,
      })),
      {
        name: "No write-off is waiting for a decision",
        ok: pending.length === 0,
        detail: pending.map((c) => c.claimNo).join(", "),
      },
    ];
  }

  async certify(user: User) {
    const result = await this.audit.write(async (tx) => {
      const failed = (await this.checks(tx)).filter((c) => !c.ok);
      const why = refusal(user, "certify") ?? (failed.length ? `Not certified. Failing: ${failed.map((c) => c.name).join("; ")}.` : null);
      if (why) {
        await this.audit.record(tx, user, "refused", `certify: ${why}`);
        return { why };
      }
      const claims = await this.claims.list(tx);
      const feeds = await this.feeds.status(tx);
      const csv = [
        "claim_no,facility,payer,billed_cents,expected_cents,paid_cents,open_cents,position,reason_code",
        ...claims.map((c) =>
          [c.claimNo, c.facility, c.payer, c.billedCents, c.expectedCents, c.paidCents, c.openCents, c.position, c.reasonCode ?? ""].join(","),
        ),
      ].join("\n");
      const sum = (key: "billedCents" | "paidCents" | "openCents") => claims.reduce((s, c) => s + c[key], 0);
      const product = await tx.certification.create({
        data: {
          certifiedBy: user.name,
          claimsAsOf: feeds[0].asOf!,
          remitsAsOf: feeds[1].asOf!,
          claimCount: claims.length,
          billedCents: sum("billedCents"),
          paidCents: sum("paidCents"),
          openCents: sum("openCents"),
          rows: csv,
          sha256: sha256(csv),
        },
      });
      await this.audit.record(tx, user, "certified", `Snapshot ${product.id}: ${claims.length} claims, ${dollars(product.openCents)} open, sha256 ${product.sha256.slice(0, 12)}.`);
      return { id: product.id };
    });
    if ("why" in result) throw new ForbiddenException(result.why);
    return result;
  }

  async list() {
    const all = await this.db.certification.findMany({ orderBy: { id: "desc" }, take: 20 });
    return all.map(({ rows, ...rest }) => ({ ...rest, intact: sha256(rows) === rest.sha256 }));
  }

  async csv(id: number) {
    const found = await this.db.certification.findUnique({ where: { id } });
    if (!found) throw new NotFoundException("No such snapshot.");
    return found.rows;
  }
}
