import { makeExecutableSchema } from "@graphql-tools/schema";
import { GraphQLError } from "graphql";
import { areas, dealers, programs, vehicles } from "./data";
import { market, publish } from "./market";

export const typeDefs = /* GraphQL */ `
  type Vehicle { id: ID!, name: String!, trim: String!, msrp: Int! }
  type Area { id: ID!, name: String! }
  type Program { id: ID!, name: String!, memberSaving: Int!, color: String! }
  type Dealer { id: ID!, name: String!, miles: Int! }
  type Bin { from: Int!, to: Int!, count: Int! }
  enum Rating { GREAT FAIR ABOVE }
  type Offer { id: ID!, dealer: String!, miles: Int!, price: Int!, memberPrice: Int!, rating: Rating!, underMsrp: Int!, published: Boolean! }
  type Market { vehicle: Vehicle!, area: Area!, program: Program!, sales: Int!, median: Int!, low: Int!, high: Int!, bins: [Bin!]!, offers: [Offer!]! }
  type Query {
    vehicles: [Vehicle!]!
    areas: [Area!]!
    programs: [Program!]!
    dealers: [Dealer!]!
    "delayMs (capped at 1500) slows one reply so the defect lab can reorder two requests."
    market(vehicleId: ID!, areaId: ID!, programId: ID! = "public", delayMs: Int = 0): Market!
  }
  type Mutation { publishOffer(vehicleId: ID!, areaId: ID!, dealerId: ID!, price: Int!): Boolean! }
`;

export interface Context { visitor: string }

const badInput = <T>(run: () => T): T => {
  try { return run(); } catch (e) {
    throw new GraphQLError((e as Error).message, { extensions: { code: "BAD_USER_INPUT" } });
  }
};

export const schema = makeExecutableSchema<Context>({
  typeDefs,
  resolvers: {
    Query: {
      vehicles: () => vehicles,
      areas: () => areas,
      programs: () => programs,
      dealers: () => dealers,
      market: async (_: unknown, a: { vehicleId: string; areaId: string; programId: string; delayMs?: number }, c: Context) => {
        const wait = Math.min(Math.max(a.delayMs ?? 0, 0), 1500);
        if (wait) await new Promise((done) => setTimeout(done, wait));
        return badInput(() => market(c.visitor, a.vehicleId, a.areaId, a.programId));
      },
    },
    Mutation: {
      publishOffer: (_: unknown, a: { vehicleId: string; areaId: string; dealerId: string; price: number }, c: Context) =>
        badInput(() => { publish(c.visitor, a.vehicleId, a.areaId, a.dealerId, a.price); return true; }),
    },
  },
});
