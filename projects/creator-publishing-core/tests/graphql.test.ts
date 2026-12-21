import { ApolloServer } from "@apollo/server";
import { makeExecutableSchema } from "@graphql-tools/schema";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { buildContext } from "../lib/context";
import { createStore, type Store } from "../lib/db";
import { resolvers, typeDefs } from "../lib/graphql";

const NOW = new Date("2026-12-20T18:00:00Z");

type GqlResult = {
  data?: Record<string, unknown> | null;
  errors?: { message: string; extensions?: { code?: string } }[];
};

describe("GraphQL API", () => {
  let store: Store;
  let server: ApolloServer;
  let cleoToken: string;

  async function gql(
    query: string,
    variables: Record<string, unknown> = {},
    token: string | null = null,
    now = NOW,
  ): Promise<GqlResult> {
    const contextValue = await buildContext(store, token, now);
    const result = await server.executeOperation({ query, variables }, { contextValue });
    if (result.body.kind !== "single") throw new Error("unexpected incremental result");
    return result.body.singleResult as GqlResult;
  }

  beforeAll(async () => {
    store = await createStore({ now: NOW });
    server = new ApolloServer({
      schema: makeExecutableSchema({ typeDefs, resolvers }),
      introspection: true,
    });
    await server.start();
    const signed = await gql(
      `mutation { signIn(memberId: "m_cleo") { token member { id role } } }`,
    );
    const payload = signed.data?.signIn as { token: string; member: { id: string; role: string } };
    expect(payload.member.role).toBe("creator");
    cleoToken = payload.token;
  });

  afterAll(async () => {
    await server.stop();
    await store.client.close();
  });

  it("lists the demo members publicly and rejects unauthenticated reads", async () => {
    const list = await gql(`{ demoMembers { id name role } }`);
    expect((list.data?.demoMembers as unknown[]).length).toBe(4);
    const names = (list.data?.demoMembers as { id: string }[]).map((m) => m.id);
    expect(names).not.toContain("m_nora");

    const denied = await gql(`{ state { workspace { name } } }`);
    expect(denied.errors?.[0].extensions?.code).toBe("UNAUTHENTICATED");
    expect((await gql(`{ me { id } }`)).data?.me).toBeNull();
  });

  it("enforces permissions on billing through the API", async () => {
    const asCleo = await gql(`{ billing { plan { id } } }`, {}, cleoToken);
    expect(asCleo.errors?.[0].extensions?.code).toBe("FORBIDDEN");
    expect(asCleo.errors?.[0].message).toContain("billing:view");

    const signInBen = await gql(`mutation { signIn(memberId: "m_ben") { token } }`);
    const benToken = (signInBen.data?.signIn as { token: string }).token;
    const asBen = await gql(
      `{ billing { plan { id } upgrades { toPlan amountCents } } }`,
      {},
      benToken,
    );
    expect(asBen.errors).toBeUndefined();
    expect((asBen.data?.billing as { upgrades: unknown[] }).upgrades).toHaveLength(2);

    const benUpgrade = await gql(
      `mutation { changePlan(plan: "pro") { id } }`,
      {},
      benToken,
    );
    expect(benUpgrade.errors?.[0].extensions?.code).toBe("FORBIDDEN");

    const signInAisha = await gql(`mutation { signIn(memberId: "m_aisha") { token } }`);
    const aishaToken = (signInAisha.data?.signIn as { token: string }).token;
    const upgrade = await gql(
      `mutation { changePlan(plan: "pro") { id status amountCents webhookEventId } }`,
      {},
      aishaToken,
    );
    const invoice = upgrade.data?.changePlan as {
      id: string;
      status: string;
      amountCents: number;
      webhookEventId: string;
    };
    expect(invoice.status).toBe("due");
    expect(invoice.amountCents).toBe(1800);

    const paid = await gql(
      `mutation ($id: ID!) { deliverInvoicePaid(invoiceId: $id) { applied duplicate plan message } }`,
      { id: invoice.id },
      aishaToken,
    );
    expect((paid.data?.deliverInvoicePaid as { applied: boolean }).applied).toBe(true);
    const replay = await gql(
      `mutation ($id: ID!) { deliverInvoicePaid(invoiceId: $id) { applied duplicate plan } }`,
      { id: invoice.id },
      aishaToken,
    );
    expect((replay.data?.deliverInvoicePaid as { duplicate: boolean }).duplicate).toBe(true);
  });

  it("walks the vertical slice: create draft, schedule, publish with retry, then reach the mobile view", async () => {
    const created = await gql(
      `mutation { createPost(title: "GraphQL slice", brief: "One slice", caption: "Hello from the slice", channelIds: ["ch_ig", "ch_x"]) { id status targets { platform } } }`,
      {},
      cleoToken,
    );
    const post = created.data?.createPost as { id: string; status: string; targets: unknown[] };
    expect(post.status).toBe("draft");
    expect(post.targets).toHaveLength(2);

    const when = new Date(NOW.getTime() - 1000).toISOString();
    const scheduled = await gql(
      `mutation ($id: ID!, $when: String!) { schedulePost(id: $id, scheduledFor: $when) { id status scheduledFor } }`,
      { id: post.id, when },
      cleoToken,
    );
    expect((scheduled.data?.schedulePost as { status: string }).status).toBe("scheduled");

    const creatorRun = await gql(`mutation { runDue { message } }`, {}, cleoToken);
    expect(creatorRun.errors?.[0].extensions?.code).toBe("FORBIDDEN");

    const signInBen = await gql(`mutation { signIn(memberId: "m_ben") { token } }`);
    const benToken = (signInBen.data?.signIn as { token: string }).token;
    const pass1 = await gql(
      `mutation { runDue { published { title platform } retrying { title platform attempt } message } }`,
      {},
      benToken,
    );
    expect((pass1.data?.runDue as { retrying: unknown[] }).retrying).toHaveLength(2);
    const pass2 = await gql(
      `mutation { runDue { completedPosts message } }`,
      {},
      benToken,
    );
    expect((pass2.data?.runDue as { completedPosts: string[] }).completedPosts).toContain(post.id);

    const state = await gql(
      `{ state { workspace { plan } usage { postsUsed postsLimit } posts { id status targets { platform status attempts } } } }`,
      {},
      cleoToken,
    );
    const view = state.data?.state as {
      workspace: { plan: string };
      usage: { postsLimit: number };
      posts: { id: string; status: string }[];
    };
    expect(view.workspace.plan).toBe("pro");
    expect(view.usage.postsLimit).toBe(30);
    expect(view.posts.find((p) => p.id === post.id)?.status).toBe("published");
  });

  it("drafts a caption through the API and labels the source", async () => {
    const publicMatrix = await gql(`{ permissionMatrix { role permissions } }`, {}, cleoToken);
    expect((publicMatrix.data?.permissionMatrix as unknown[]).length).toBe(4);
    const drafted = await gql(
      `mutation { draftCaption(brief: "New pastel set lands Friday", platform: "x") { caption source limit note } }`,
      {},
      cleoToken,
    );
    const out = drafted.data?.draftCaption as { caption: string; source: string; limit: number };
    expect(out.limit).toBe(280);
    expect(out.caption.length).toBeLessThanOrEqual(280);
    expect(out.source.length).toBeGreaterThan(0);
  });

  it("resets the demo workspace", async () => {
    const reset = await gql(`mutation { resetDemo }`, {}, cleoToken);
    expect(reset.data?.resetDemo).toBe(true);
    const after = await gql(
      `mutation { signIn(memberId: "m_cleo") { token } }`,
    );
    const token = (after.data?.signIn as { token: string }).token;
    const state = await gql(`{ state { workspace { plan } posts { id } } }`, {}, token);
    const view = state.data?.state as { workspace: { plan: string }; posts: unknown[] };
    expect(view.workspace.plan).toBe("starter");
    expect(view.posts).toHaveLength(5);
  });
});
