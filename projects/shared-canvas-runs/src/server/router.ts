import { TRPCError, initTRPC } from "@trpc/server";
import { z } from "zod";
import { Rejected, opSchema } from "../shared/ops.ts";
import type { Rooms } from "./room.ts";

const t = initTRPC.context<{ rooms: Rooms }>().create();
export const roomId = z.string().regex(/^[a-z0-9]{6,20}$/);
const who = z.string().min(1).max(20);
const input = z.object({ room: roomId, who });

export const appRouter = t.router({
  snapshot: t.procedure.input(z.object({ room: roomId })).query(({ ctx, input }) => ctx.rooms.get(input.room).snapshot()),
  edit: t.procedure.input(input.extend({ op: opSchema })).mutation(({ ctx, input }) => {
    try {
      ctx.rooms.get(input.room).apply(input.op, input.who);
    } catch (e) {
      if (e instanceof Rejected) throw new TRPCError({ code: "CONFLICT", message: e.message });
      throw e;
    }
  }),
  reset: t.procedure.input(input).mutation(({ ctx, input }) => {
    const room = ctx.rooms.get(input.room);
    if (room.snapshot().running) throw new TRPCError({ code: "CONFLICT", message: "Wait for the run to finish." });
    room.reset(input.who);
  }),
  /* Returns once the run has started; progress reaches every client over the room socket. */
  run: t.procedure.input(input).mutation(({ ctx, input }) => {
    const room = ctx.rooms.get(input.room);
    if (room.snapshot().running) throw new TRPCError({ code: "CONFLICT", message: "A run is already going on this canvas." });
    void room.run(input.who);
  }),
});
export type AppRouter = typeof appRouter;
