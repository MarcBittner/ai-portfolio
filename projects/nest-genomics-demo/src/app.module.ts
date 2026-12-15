import { Module } from '@nestjs/common';
import { GraphQLModule } from '@nestjs/graphql';
import { ApolloDriver, ApolloDriverConfig } from '@nestjs/apollo';
import { DbService } from './db';
import { HttpController } from './http.controller';
import { OrdersService } from './orders.service';
import { PatientsService } from './patients.service';
import { DeskResolver } from './resolvers';
import { ResultsService } from './results.service';
import { SDL } from './schema';
import { SeedService } from './seed';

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
  controllers: [HttpController],
  providers: [DbService, SeedService, PatientsService, OrdersService, ResultsService, DeskResolver],
})
export class AppModule {}
