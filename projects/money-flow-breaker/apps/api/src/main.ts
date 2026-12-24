import 'reflect-metadata';
import { Module } from '@nestjs/common';
import { NestFactory } from '@nestjs/core';
import type { NestExpressApplication } from '@nestjs/platform-express';
import { ApiController, HealthController, HookController, StandInController } from './controllers.js';
import { Database } from './database.js';
import { Kill } from './kill.js';
import { Maps } from './maps.js';
import { Tasks } from './tasks.js';
import { visitor } from './visitor.js';

@Module({
  controllers: [HealthController, ApiController, StandInController, HookController],
  providers: [Tasks, Database, Maps, Kill],
})
class AppModule {}

const app = await NestFactory.create<NestExpressApplication>(AppModule, { rawBody: true, logger: ['error', 'warn'] });
app.disable('x-powered-by');
app.use('/api', visitor);
app.enableShutdownHooks();
const port = Number(process.env.API_PORT ?? 4000);
app.get(Kill).baseUrl = `http://127.0.0.1:${port}`;
await app.listen(port, '127.0.0.1');
console.log(`API on 127.0.0.1:${port}`);
