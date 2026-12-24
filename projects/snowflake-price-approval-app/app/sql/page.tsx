import { log, sqlFile } from "@/lib/warehouse";

export const dynamic = "force-dynamic";

const FILES = [
  ["02_views.sql", "The rules and the row scope. Who sees a request and who may decide it are both columns here."],
  ["decide.sql", "The whole approval write. It changes a row only when the view allows this user."],
  ["raise.sql", "A new request. It inserts nothing when the account is outside the user's region."],
  ["01_tables.sql", "Tables."],
];

export default function Sql() {
  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">The Snowflake backend</h1>
      {FILES.map(([file, note]) => (
        <section key={file} className="space-y-2">
          <h2 className="font-mono text-sm font-semibold">sql/{file}</h2>
          <p className="text-sm text-slate-600">{note}</p>
          <pre>{sqlFile(file)}</pre>
        </section>
      ))}
      <section className="space-y-2">
        <h2 className="text-sm font-semibold">Last statements this app ran</h2>
        {log.length === 0 && <p className="text-sm text-slate-600">None yet. Open Requests first.</p>}
        {log.map((entry, i) => (
          <div key={i}>
            <p className="text-xs text-slate-500">{entry.at.slice(11, 19)} UTC, {entry.rows} rows</p>
            <pre>{entry.sql}</pre>
          </div>
        ))}
      </section>
    </div>
  );
}
