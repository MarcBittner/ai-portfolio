import { Module } from '@nestjs/common';
import { GraphQLModule } from '@nestjs/graphql';
import { ApolloDriver, ApolloDriverConfig } from '@nestjs/apollo';
import { HealthController } from './health.controller';
import { GateResolver } from './resolvers';
import { SDL } from './schema';
import { SessionStore } from './session';

@Module({
  imports: [
    GraphQLModule.forRoot<ApolloDriverConfig>({
      driver: ApolloDriver,
      typeDefs: SDL,
      playground: false,
      introspection: true,
      context: ({ req }: { req: unknown }) => ({ req }),
    }),
  ],
  controllers: [HealthController],
  providers: [SessionStore, GateResolver],
})
export class AppModule {}
