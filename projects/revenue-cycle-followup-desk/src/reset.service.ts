import { Injectable, OnApplicationBootstrap } from "@nestjs/common";
import { AuditService } from "./audit.service";
import { FeedsService } from "./feeds.service";
import { PrismaService } from "./prisma.service";

@Injectable()
export class ResetService implements OnApplicationBootstrap {
  constructor(
    private readonly db: PrismaService,
    private readonly audit: AuditService,
    private readonly feeds: FeedsService,
  ) {}

  async onApplicationBootstrap() {
    if ((await this.db.batch.count()) === 0) await this.reset();
  }

  // TRUNCATE bypasses the row trigger on purpose: this exists only to restore the sample data.
  async reset() {
    await this.audit.write(
      (tx) =>
        tx.$executeRaw`TRUNCATE "Batch", "Claim", "Remit", "BillingRequest", "AuditEvent", "Certification" RESTART IDENTITY CASCADE`,
    );
    await this.feeds.receive("good", null);
    return { ok: true };
  }
}
