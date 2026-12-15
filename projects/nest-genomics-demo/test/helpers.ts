import { randomUUID } from 'crypto';
import request from 'supertest';
import { NestExpressApplication } from '@nestjs/platform-express';
import { createApp } from '../src/main';

export async function boot(): Promise<NestExpressApplication> {
  const app = await createApp();
  await app.init();
  return app;
}

export const newSid = (): string => `t-${randomUUID()}`;

export async function gql(app: NestExpressApplication, sid: string, query: string, variables: Record<string, unknown> = {}) {
  const r = await request(app.getHttpServer()).post('/graphql').set('x-demo-session', sid).send({ query, variables });
  return r.body as { data?: any; errors?: { message: string; extensions?: { code?: string } }[] };
}

export async function data(app: NestExpressApplication, sid: string, query: string, variables: Record<string, unknown> = {}) {
  const r = await gql(app, sid, query, variables);
  if (r.errors) throw new Error(JSON.stringify(r.errors));
  return r.data;
}
