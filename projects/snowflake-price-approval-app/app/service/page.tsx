import { readFileSync } from "node:fs";
import { join } from "node:path";
import { sqlFile } from "@/lib/warehouse";

export const dynamic = "force-dynamic";

export default function Service() {
  const spec = readFileSync(join(process.cwd(), "spcs", "service.yaml"), "utf8");
  const snowflake = process.env.WAREHOUSE === "snowflake";
  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Snowpark Container Services</h1>
      <p className="rounded-lg border border-slate-200 bg-white p-4 text-sm">
        This instance runs on <strong>{snowflake ? "Snowflake" : "DuckDB inside its own container, with sample data"}</strong>.
        With <code>WAREHOUSE=snowflake</code> the same image signs in with the token the service mounts and takes the user from
        the <code>Sf-Context-Current-User</code> header. Readiness is <a className="text-sky-700 underline" href="/health">/health</a>.
      </p>
      <section className="space-y-2">
        <h2 className="font-mono text-sm font-semibold">spcs/service.yaml</h2>
        <pre>{spec}</pre>
      </section>
      <section className="space-y-2">
        <h2 className="font-mono text-sm font-semibold">sql/snowflake/setup.sql</h2>
        <pre>{sqlFile("snowflake/setup.sql")}</pre>
      </section>
    </div>
  );
}
