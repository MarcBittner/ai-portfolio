import { PrismaClient } from "@prisma/client";
import { reconcile, type Order, type Status } from "./reconcile";
import { JOB, LINES, ORDERS, SAMPLES } from "./seed";

const globals = globalThis as unknown as { prisma?: PrismaClient };
export const db = (globals.prisma ??= new PrismaClient());

export async function reset() {
  await db.$transaction([
    db.$executeRaw`TRUNCATE "ChangeOrder", "BidLine" RESTART IDENTITY CASCADE`,
    db.bidLine.createMany({ data: LINES }),
    db.changeOrder.createMany({ data: ORDERS }),
  ]);
}

export async function state() {
  if ((await db.bidLine.count()) === 0) await reset();
  const [lines, orders] = await Promise.all([
    db.bidLine.findMany({ orderBy: { code: "asc" } }),
    db.changeOrder.findMany({ orderBy: { id: "desc" } }),
  ]);
  const typed = orders.map((o): Order & { id: number } => ({ ...o, status: o.status as Status }));
  return { job: JOB, samples: SAMPLES, report: reconcile(lines, typed), orders: typed };
}
