import request from "supertest";
import { createApp } from "../src/server/app";

let app: Awaited<ReturnType<typeof createApp>>;
beforeAll(async () => { app = await createApp(); });

test("the server renders the offers into the first response", async () => {
  const res = await request(app).get("/?vehicle=summit-pickup&area=valley&program=credit-union");
  expect(res.status).toBe(200);
  expect(res.text).toContain("Bayside Motors");
  expect(res.text).toContain("Harbor Credit Union members save");
  expect(res.headers["cache-control"]).toBe("private, no-store");
});

test("publishing through GraphQL changes the next server render for that visitor", async () => {
  const agent = request.agent(app);
  await agent.get("/");
  const reply = await agent.post("/graphql").send({ query: 'mutation { publishOffer(vehicleId:"ridgeline-suv", areaId:"coast", dealerId:"junction", price: 36123) }' });
  expect(reply.body.data.publishOffer).toBe(true);
  expect((await agent.get("/")).text).toContain("$36,123");
  expect((await request(app).get("/")).text).not.toContain("$36,123");
});

test("a bad offer comes back as a GraphQL input error", async () => {
  const reply = await request(app).post("/graphql").send({ query: 'mutation { publishOffer(vehicleId:"ridgeline-suv", areaId:"coast", dealerId:"junction", price: 1) }' });
  expect(reply.body.errors[0].extensions.code).toBe("BAD_USER_INPUT");
});

test("health and unknown paths", async () => {
  expect((await request(app).get("/health")).status).toBe(200);
  expect((await request(app).get("/nope")).status).toBe(404);
});
