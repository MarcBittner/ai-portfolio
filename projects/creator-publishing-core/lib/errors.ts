export type ErrorCode =
  | "UNAUTHENTICATED"
  | "FORBIDDEN"
  | "QUOTA_REACHED"
  | "BAD_INPUT"
  | "NOT_FOUND"
  | "CONFLICT";

export class AppError extends Error {
  code: ErrorCode;

  constructor(code: ErrorCode, message: string) {
    super(message);
    this.name = "AppError";
    this.code = code;
  }
}
