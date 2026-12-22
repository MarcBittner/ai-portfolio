import { CanActivate, ExecutionContext, Injectable, UnauthorizedException, createParamDecorator } from "@nestjs/common";
import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";
import { USERS, User } from "./domain/policy";

const secret = randomBytes(32);
const sign = (id: string) => createHmac("sha256", secret).update(id).digest("hex");

export function issueToken(id: string): string | null {
  return USERS.some((u) => u.id === id) ? `${id}.${sign(id)}` : null;
}

export function userFor(token: string): User | null {
  const [id, mac] = token.split(".");
  if (!id || !mac) return null;
  const given = Buffer.from(mac);
  const want = Buffer.from(sign(id));
  if (given.length !== want.length || !timingSafeEqual(given, want)) return null;
  return USERS.find((u) => u.id === id) ?? null;
}

@Injectable()
export class SessionGuard implements CanActivate {
  canActivate(context: ExecutionContext): boolean {
    const request = context.switchToHttp().getRequest();
    const user = userFor(String(request.headers.authorization ?? "").replace(/^Bearer /, ""));
    if (!user) throw new UnauthorizedException("Choose a user to sign in.");
    request.user = user;
    return true;
  }
}

export const CurrentUser = createParamDecorator((_: unknown, context: ExecutionContext): User => context.switchToHttp().getRequest().user);
