import { Args, Context, Mutation, Query, Resolver } from '@nestjs/graphql';
import { LABS } from './labs';
import { OrdersService } from './orders.service';
import { PatientsService } from './patients.service';
import { ResultsService } from './results.service';
import { SeedService } from './seed';
import { sidFrom } from './session';

type Ctx = { req: any };

@Resolver()
export class DeskResolver {
  constructor(
    private readonly seed: SeedService,
    private readonly patients: PatientsService,
    private readonly orders: OrdersService,
    private readonly results: ResultsService,
  ) {}

  private async sid(ctx: Ctx): Promise<string> {
    const sid = sidFrom(ctx.req);
    await this.seed.ensure(sid);
    return sid;
  }

  private async session(sid: string) {
    return { sid, labFailNext: await this.orders.labFailNext(sid) };
  }

  @Query('patients') async listPatients(@Args('consentedOnly') consentedOnly: boolean | null, @Context() ctx: Ctx) {
    return this.patients.list(await this.sid(ctx), !!consentedOnly);
  }

  @Query('patient') async getPatient(@Args('id') id: string, @Context() ctx: Ctx) {
    return this.patients.get(await this.sid(ctx), id);
  }

  @Query('labs') labs() {
    return LABS;
  }

  @Query('orders') async listOrders(@Args('status') status: string | null, @Context() ctx: Ctx) {
    return this.orders.list(await this.sid(ctx), status ?? undefined);
  }

  @Query('order') async getOrder(@Args('id') id: string, @Context() ctx: Ctx) {
    return this.orders.get(await this.sid(ctx), id);
  }

  @Query('results') async listResults(@Context() ctx: Ctx) {
    return this.results.list(await this.sid(ctx));
  }

  @Query('webhookLog') async webhookLog(@Context() ctx: Ctx) {
    return this.results.webhookLog(await this.sid(ctx));
  }

  @Query('ehrReports') async ehrReports(@Args('patientId') patientId: string | null, @Context() ctx: Ctx) {
    return this.results.ehrReports(await this.sid(ctx), patientId);
  }

  @Query('reconciliation') async reconciliation(@Args('days') days: number | null, @Context() ctx: Ctx) {
    return this.results.reconciliation(await this.sid(ctx), days ?? 5);
  }

  @Query('session') async sessionInfo(@Context() ctx: Ctx) {
    return this.session(await this.sid(ctx));
  }

  @Mutation('recordConsent')
  async recordConsent(
    @Args('patientId') patientId: string,
    @Args('educationViewed') educationViewed: boolean,
    @Args('signedBy') signedBy: string,
    @Context() ctx: Ctx,
  ) {
    const sid = await this.sid(ctx);
    await this.orders.recordConsent(sid, patientId, educationViewed, signedBy);
    return this.patients.get(sid, patientId);
  }

  @Mutation('placeOrder')
  async placeOrder(
    @Args('patientId') patientId: string,
    @Args('labCode') labCode: string,
    @Args('idempotencyKey') key: string,
    @Context() ctx: Ctx,
  ) {
    return this.orders.place(await this.sid(ctx), patientId, labCode, key);
  }

  @Mutation('retryOrder') async retryOrder(@Args('orderId') orderId: string, @Context() ctx: Ctx) {
    return this.orders.retry(await this.sid(ctx), orderId);
  }

  @Mutation('armLabFault') async armLabFault(@Args('count') count: number, @Context() ctx: Ctx) {
    const sid = await this.sid(ctx);
    await this.orders.armFault(sid, count);
    return this.session(sid);
  }

  @Mutation('simulateLabWebhook')
  async simulate(@Args('kind') kind: string, @Args('orderId') orderId: string | null, @Context() ctx: Ctx) {
    return this.results.simulate(await this.sid(ctx), kind, orderId);
  }

  @Mutation('repairOrphan')
  async repairOrphan(@Args('resultId') resultId: string, @Args('orderId') orderId: string, @Context() ctx: Ctx) {
    return this.results.repairOrphan(await this.sid(ctx), resultId, orderId);
  }

  @Mutation('repairStale') async repairStale(@Args('orderId') orderId: string, @Context() ctx: Ctx) {
    return this.results.repairStale(await this.sid(ctx), orderId);
  }

  @Mutation('resetSession') async reset(@Context() ctx: Ctx) {
    const sid = sidFrom(ctx.req);
    await this.seed.reset(sid);
    return this.session(sid);
  }
}
