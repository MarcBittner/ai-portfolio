import { BadRequestException, ForbiddenException, Injectable, NotFoundException } from "@nestjs/common";
import { Prisma } from "@prisma/client";
import { AuditService } from "./audit.service";
import { REASONS, position } from "./domain/claims";
import { Action, User, refusal } from "./domain/policy";
import { dollars } from "./domain/contract";
import { PrismaService } from "./prisma.service";

type ClaimRow = Prisma.ClaimGetPayload<{ include: { remits: true } }>;

export const CLAIM_ACTIONS: Action[] = ["take", "note", "rebill", "request_writeoff", "approve_writeoff", "reject_writeoff"];

@Injectable()
export class ClaimsService {
  constructor(
    private readonly db: PrismaService,
    private readonly audit: AuditService,
  ) {}

  private view(claim: ClaimRow, now = new Date()) {
    const { remits: _remits, batchId, ...fields } = claim;
    const p = position(claim, now);
    return {
      ...fields,
      ...p,
      reason: p.reasonCode ? REASONS[p.reasonCode] ?? p.reasonCode : null,
      daysToDeadline: Math.ceil((claim.filingDeadline.getTime() - now.getTime()) / 86_400_000),
      batchId,
    };
  }

  async list(client: Prisma.TransactionClient = this.db) {
    const claims = await client.claim.findMany({ include: { remits: { orderBy: { postedOn: "asc" } } }, orderBy: { claimNo: "asc" } });
    return claims.map((c) => this.view(c));
  }

  async detail(claimNo: string, user: User) {
    const claim = await this.db.claim.findUnique({ where: { claimNo }, include: { remits: { orderBy: { postedOn: "asc" } } } });
    if (!claim) throw new NotFoundException("No such claim.");
    const view = this.view(claim);
    return {
      ...view,
      remits: claim.remits,
      requests: await this.db.billingRequest.findMany({ where: { claimNo }, orderBy: { id: "desc" } }),
      history: await this.db.auditEvent.findMany({ where: { claimNo }, orderBy: { seq: "desc" } }),
      actions: CLAIM_ACTIONS.map((action) => ({ action, blocked: refusal(user, action, view) })),
    };
  }

  async act(claimNo: string, action: Action, note: string, user: User) {
    if (!CLAIM_ACTIONS.includes(action)) throw new BadRequestException("Unknown action.");
    note = note.trim().slice(0, 400);
    if ((action === "note" || action === "request_writeoff") && !note) throw new BadRequestException("Write a note first.");

    const blocked = await this.audit.write(async (tx) => {
      const claim = await tx.claim.findUnique({ where: { claimNo }, include: { remits: true } });
      if (!claim) throw new NotFoundException("No such claim.");
      const view = this.view(claim);
      const why = refusal(user, action, view);
      if (why) {
        await this.audit.record(tx, user, "refused", `${action}: ${why}`, claimNo);
        return why;
      }
      const data: Prisma.ClaimUpdateInput = {};
      if (action === "take") Object.assign(data, { owner: user.name, followUp: claim.followUp === "none" ? "working" : claim.followUp });
      if (action === "rebill") {
        Object.assign(data, { followUp: "rebill_requested", owner: claim.owner ?? user.name });
        await tx.billingRequest.create({ data: { claimNo, note: note || "Correct and resubmit.", requestedBy: user.name } });
      }
      if (action === "request_writeoff") Object.assign(data, { followUp: "writeoff_pending", writeoffRequester: user.name });
      if (action === "approve_writeoff") data.followUp = "written_off";
      if (action === "reject_writeoff") Object.assign(data, { followUp: "working", writeoffRequester: null });
      await tx.claim.update({ where: { claimNo }, data });
      const detail = {
        take: "Took ownership.",
        note,
        rebill: `Sent a rebill request to the billing system. ${note}`.trim(),
        request_writeoff: `Asked to write off ${dollars(view.openCents)}. ${note}`,
        approve_writeoff: `Approved writing off ${dollars(view.openCents)}. ${note}`.trim(),
        reject_writeoff: `Rejected the write-off. ${note}`.trim(),
        certify: "",
      }[action];
      await this.audit.record(tx, user, action, detail, claimNo);
      return null;
    });
    // Thrown after commit so the refused attempt stays in the history.
    if (blocked) throw new ForbiddenException(blocked);
    return this.detail(claimNo, user);
  }
}
