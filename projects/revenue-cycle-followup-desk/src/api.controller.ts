import { BadRequestException, Body, Controller, Get, Header, Param, ParseIntPipe, Post, UnauthorizedException, UseGuards } from "@nestjs/common";
import { AuditService } from "./audit.service";
import { CurrentUser, SessionGuard, issueToken } from "./auth";
import { CertifyService } from "./certify.service";
import { ClaimsService } from "./claims.service";
import { SCENARIOS, Scenario } from "./domain/platform";
import { Action, USERS, User, refusal } from "./domain/policy";
import { FeedsService } from "./feeds.service";
import { ResetService } from "./reset.service";

@Controller()
export class PublicController {
  @Get("health")
  health() {
    return { ok: true };
  }

  @Get("api/users")
  users() {
    return USERS;
  }

  @Post("api/session")
  session(@Body() body: { userId?: string }) {
    const token = issueToken(String(body?.userId));
    if (!token) throw new UnauthorizedException("No such user.");
    return { token };
  }
}

@Controller("api")
@UseGuards(SessionGuard)
export class ApiController {
  constructor(
    private readonly claims: ClaimsService,
    private readonly feeds: FeedsService,
    private readonly certifications: CertifyService,
    private readonly audit: AuditService,
    private readonly resetter: ResetService,
  ) {}

  @Get("overview")
  async overview(@CurrentUser() user: User) {
    return {
      claims: await this.claims.list(),
      feeds: await this.feeds.status(),
      batches: await this.feeds.history(),
      checks: await this.certifications.checks(),
      certifications: await this.certifications.list(),
      scenarios: SCENARIOS,
      certifyBlocked: refusal(user, "certify"),
    };
  }

  @Get("claims/:claimNo")
  claim(@Param("claimNo") claimNo: string, @CurrentUser() user: User) {
    return this.claims.detail(claimNo, user);
  }

  @Post("claims/:claimNo/actions")
  act(@Param("claimNo") claimNo: string, @Body() body: { action?: Action; note?: string }, @CurrentUser() user: User) {
    return this.claims.act(claimNo, body?.action as Action, String(body?.note ?? ""), user);
  }

  @Post("deliveries")
  deliver(@Body() body: { scenario?: Scenario }, @CurrentUser() user: User) {
    if (!body?.scenario || !Object.hasOwn(SCENARIOS, body.scenario)) throw new BadRequestException("Unknown delivery.");
    return this.feeds.receive(body.scenario, user);
  }

  @Post("certifications")
  certify(@CurrentUser() user: User) {
    return this.certifications.certify(user);
  }

  @Get("certifications/:id/csv")
  @Header("content-type", "text/csv")
  csv(@Param("id", ParseIntPipe) id: number) {
    return this.certifications.csv(id);
  }

  @Get("audit")
  history() {
    return this.audit.list();
  }

  @Get("audit/verify")
  verify() {
    return this.audit.verify();
  }

  @Post("reset")
  reset() {
    return this.resetter.reset();
  }
}
