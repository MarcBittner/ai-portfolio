import { Injectable } from "@nestjs/common";
import { Prisma } from "@prisma/client";
import { GENESIS, entryHash, verifyChain } from "./domain/audit";
import { User } from "./domain/policy";
import { PrismaService } from "./prisma.service";

@Injectable()
export class AuditService {
  constructor(private readonly db: PrismaService) {}

  /** Every write goes through here so changes and their audit rows commit together, one writer at a time. */
  write<T>(work: (tx: Prisma.TransactionClient) => Promise<T>): Promise<T> {
    return this.db.$transaction(
      async (tx) => {
        await tx.$executeRaw`SELECT pg_advisory_xact_lock(1)`;
        return work(tx);
      },
      { timeout: 20_000, maxWait: 20_000 },
    );
  }

  async record(tx: Prisma.TransactionClient, user: Pick<User, "name" | "role"> | null, action: string, detail: string, claimNo: string | null = null) {
    const last = await tx.auditEvent.findFirst({ orderBy: { seq: "desc" } });
    const entry = {
      seq: (last?.seq ?? 0) + 1,
      at: new Date().toISOString(),
      actor: user?.name ?? "system",
      role: user?.role ?? "system",
      action,
      claimNo,
      detail,
      prevHash: last?.hash ?? GENESIS,
    };
    await tx.auditEvent.create({ data: { ...entry, hash: entryHash(entry) } });
  }

  list() {
    return this.db.auditEvent.findMany({ orderBy: { seq: "desc" }, take: 200 });
  }

  async verify() {
    return verifyChain(await this.db.auditEvent.findMany({ orderBy: { seq: "asc" } }));
  }
}
