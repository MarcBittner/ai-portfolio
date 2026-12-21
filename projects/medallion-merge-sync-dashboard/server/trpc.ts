import { initTRPC } from "@trpc/server";
import { z } from "zod";
import { ADRS, TABLES } from "@/lib/governance";
import { mergeStatements, runBatch } from "@/lib/pipeline";
import { repository } from "@/lib/repository";
import { BatchId, DashboardFilter, DataPath } from "@/lib/schemas";
import { resetState, state } from "@/lib/store";
import { syncToReadModel } from "@/lib/sync";

const t = initTRPC.create();

export const appRouter = t.router({
  dashboard: t.router({
    summary: t.procedure.input(DashboardFilter).query(({ input }) => repository.summary(input)),
    filters: t.procedure.query(() => ({ clients: repository.clients(), months: repository.months() })),
    deals: t.procedure.input(DashboardFilter).query(({ input }) => repository.deals(input)),
  }),
  pipeline: t.router({
    status: t.procedure.query(() => ({ ...repository.counts(), runs: repository.runs() })),
    load: t.procedure.input(z.object({ batch: BatchId, path: DataPath })).mutation(({ input }) => {
      const s = state();
      const run = runBatch(s.warehouse, input.batch, input.path);
      const sync = syncToReadModel(s.warehouse, s.readModel);
      s.runs.push(run);
      return { run, sync };
    }),
    reset: t.procedure.mutation(() => (resetState(), { ok: true })),
    sql: t.procedure.query(() => mergeStatements()),
  }),
  governance: t.router({
    ownership: t.procedure.query(() => ({ tables: TABLES.map(({ table, layer, owner, adr }) => ({ table, layer, owner, adr: adr ?? null })), adrs: ADRS })),
  }),
});

export type AppRouter = typeof appRouter;
