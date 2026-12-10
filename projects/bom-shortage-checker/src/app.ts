import "reflect-metadata";
import { ApolloDriver, ApolloDriverConfig } from "@nestjs/apollo";
import { Controller, DynamicModule, Get, Inject, Module } from "@nestjs/common";
import { Args, GraphQLModule, Mutation, Query, Resolver } from "@nestjs/graphql";
import { typeDefs } from "./schema";
import { BomService, CheckInput } from "./service";

@Resolver()
class BomResolver {
  constructor(@Inject(BomService) private bom: BomService) {}

  @Query("sampleBom") sampleBom() { return this.bom.sample(); }
  @Query("eval") evalRows() { return this.bom.evalRows(); }
  @Query("check") check(@Args("session") s: string, @Args("input") input: CheckInput) { return this.bom.check(s, input); }
  @Query("events") events(@Args("session") s: string) { return this.bom.events(s); }

  @Mutation("suggestMatch") suggest(@Args("session") s: string, @Args("text") text: string) { return this.bom.suggest(s, text); }
  @Mutation("approveSubstitute") approve(
    @Args("session") s: string, @Args("partId") partId: string,
    @Args("substituteId") substituteId: string, @Args("approvedBy") by: string,
  ) { return this.bom.approve(s, partId, substituteId, by); }
  @Mutation("reset") reset(@Args("session") s: string) { return this.bom.reset(s); }
}

@Controller()
class HealthController {
  constructor(@Inject(BomService) private bom: BomService) {}

  @Get("health") async health() {
    await this.bom.ping();
    return { ok: true };
  }
}

@Module({})
export class AppModule {
  static with(service: BomService): DynamicModule {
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
      providers: [BomResolver, { provide: BomService, useValue: service }],
    };
  }
}
