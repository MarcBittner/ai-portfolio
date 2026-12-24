import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "./generated/client";

const g = globalThis as unknown as { prisma?: PrismaClient };

/** Created on first use, so that a build needs no database. */
export function db(): PrismaClient {
  return (g.prisma ??= new PrismaClient({
    adapter: new PrismaPg({ connectionString: process.env.DATABASE_URL, max: 5, connectionTimeoutMillis: 5000 }),
    transactionOptions: { maxWait: 8000, timeout: 10000 },
  }));
}
