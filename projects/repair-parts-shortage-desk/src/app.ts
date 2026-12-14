import "reflect-metadata";
import { ApolloDriver, ApolloDriverConfig } from "@nestjs/apollo";
import { Controller, DynamicModule, Get, Inject, Module } from "@nestjs/common";
import { Args, GraphQLModule, Mutation, Query, Resolver } from "@nestjs/graphql";
import { typeDefs } from "./schema";
import { PartsService, CheckInput } from "./service";

@Resolver()
class PartsResolver {
  constructor(@Inject(PartsService) private svc: PartsService) {}

  @Query("sampleOrders") sampleOrders() { return this.svc.sample(); }
  @Query("eval") evalRows() { return this.svc.evalRows(); }
  @Query("check") check(@Args("session") s: string, @Args("input") input: CheckInput) { return this.svc.check(s, input); }
  @Query("events") events(@Args("session") s: string) { return this.svc.events(s); }

  @Mutation("suggestMatch") suggest(@Args("session") s: string, @Args("text") text: string) { return this.svc.suggest(s, text); }
  @Mutation("approveSubstitute") approve(
    @Args("session") s: string, @Args("partId") partId: string,
    @Args("substituteId") substituteId: string, @Args("approvedBy") by: string,
  ) { return this.svc.approve(s, partId, substituteId, by); }
  @Mutation("reset") reset(@Args("session") s: string) { return this.svc.reset(s); }
}

@Controller()
class HealthController {
  constructor(@Inject(PartsService) private svc: PartsService) {}

  @Get("health") async health() {
    await this.svc.ping();
    return { ok: true };
  }
}

@Module({})
export class AppModule {
  static with(service: PartsService): DynamicModule {
    return {
      module: AppModule,
      imports: [GraphQLModule.forRoot<ApolloDriverConfig>({
        driver: ApolloDriver,
        typeDefs,
        path: "/graphql",
        playground: false,
        introspection: true,
        includeStacktraceInErrorResponses: false,
      })],
      controllers: [HealthController],
      providers: [PartsResolver, { provide: PartsService, useValue: service }],
    };
  }
}
