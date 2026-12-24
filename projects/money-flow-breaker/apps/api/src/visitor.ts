import { randomUUID } from 'node:crypto';
import { createParamDecorator } from '@nestjs/common';
import type { ExecutionContext } from '@nestjs/common';
import type { NextFunction, Request, Response } from 'express';
import { z } from 'zod';

const COOKIE = 'visitor';
type WithBrowser = Request & { browser?: string };

/** A random id for each browser, readable by the server only. There is no sign-in. */
export function visitor(request: WithBrowser, response: Response, next: NextFunction) {
  const found = new RegExp(`(?:^|; )${COOKIE}=([^;]+)`).exec(request.header('cookie') ?? '')?.[1];
  const known = z.uuid().safeParse(found);
  request.browser = known.success ? known.data : randomUUID();
  if (!known.success) response.cookie(COOKIE, request.browser, { httpOnly: true, sameSite: 'lax', maxAge: 24 * 60 * 60_000 });
  next();
}

export const Browser = createParamDecorator((_: unknown, context: ExecutionContext) => context.switchToHttp().getRequest<WithBrowser>().browser!);
