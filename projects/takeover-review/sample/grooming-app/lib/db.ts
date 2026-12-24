import postgres from "postgres";

// The server's own connection. It owns the tables, so row level security does not apply to it.
export const sql = postgres(process.env.DATABASE_URL!, { max: 5 });
