import { AddressInfo } from 'net';
import { NestExpressApplication } from '@nestjs/platform-express';
import { createApp } from '../src/main';

describe('boot', () => {
  let app: NestExpressApplication;
  afterAll(async () => { await app.close(); });

  it('listens on a port and answers GET /health with 200', async () => {
    app = await createApp();
    await app.listen(0, '0.0.0.0');
    const { port } = app.getHttpServer().address() as AddressInfo;
    const r = await fetch(`http://127.0.0.1:${port}/health`);
    expect(r.status).toBe(200);
    expect(await r.json()).toEqual({ status: 'ok' });
  });
});
