import { Controller, Get, Headers, Post, Req, Res } from '@nestjs/common';
import { Request, Response } from 'express';
import { DbService } from './db';
import { ResultsService } from './results.service';
import { SeedService } from './seed';
import { sidFrom } from './session';

@Controller()
export class HttpController {
  constructor(private readonly db: DbService, private readonly results: ResultsService, private readonly seed: SeedService) {}

  @Get('health')
  async health() {
    await this.db.q('SELECT 1');
    return { status: 'ok' };
  }

  @Post('webhooks/lab')
  async webhook(
    @Req() req: Request & { rawBody?: Buffer },
    @Res({ passthrough: true }) res: Response,
    @Headers('x-lab-code') labCode: string,
    @Headers('x-lab-signature') signature: string,
  ) {
    const sid = sidFrom(req);
    await this.seed.ensure(sid);
    const raw = req.rawBody ?? Buffer.from(JSON.stringify(req.body ?? {}));
    const out = await this.results.ingest(sid, String(labCode ?? ''), raw, signature);
    res.status(out.httpStatus);
    return out;
  }
}
