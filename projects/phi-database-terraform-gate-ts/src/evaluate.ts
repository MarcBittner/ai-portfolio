import { draftFix, review, verify } from "./rules";
import { APP_ONLY, SAMPLES, db, plan, rc, sgRule, tls } from "./samples";
import { Plan } from "./types";

type Case = [string, Plan, string[]];

const fromSample = (key: string, rules: string[]): Case => [SAMPLES[key].title, SAMPLES[key].plan, rules];

export const CASES: Case[] = [
  fromSample("public", ["DB-PUBLIC", "NET-5432"]),
  fromSample("replica", ["DB-ENCRYPT", "DB-PUBLIC", "DB-TLS"]),
  fromSample("newdb", ["DB-BACKUP", "DB-ENCRYPT", "DB-PROTECT"]),
  fromSample("rename", ["DB-DESTROY"]),
  fromSample("safe", []),
  ["Port range that happens to include 5432", plan(rc("aws_security_group_rule.debug", ["create"], sgRule({ from_port: 1024, to_port: 65535, cidr_blocks: ["0.0.0.0/0"] }))), ["NET-5432"]],
  ["All protocols from anywhere over IPv6", plan(rc("aws_vpc_security_group_ingress_rule.any", ["create"], { ip_protocol: "-1", cidr_ipv6: "::/0" })), ["NET-5432"]],
  ["HTTPS open on the load balancer", plan(rc("aws_security_group_rule.https", ["create"], sgRule({ from_port: 443, to_port: 443, cidr_blocks: ["0.0.0.0/0"] }))), []],
  ["Outbound rule to anywhere", plan(rc("aws_security_group_rule.out", ["create"], sgRule({ type: "egress", cidr_blocks: ["0.0.0.0/0"] }))), []],
  ["Postgres from the app only", plan(rc("aws_security_group_rule.app", ["create"], sgRule(APP_ONLY))), []],
  ["TLS enforced", plan(rc("aws_db_parameter_group.main", ["update"], tls("1"))), []],
  ["Old firewall rule removed", plan(rc("aws_security_group_rule.old", ["delete"], null, sgRule({ cidr_blocks: ["0.0.0.0/0"] }))), []],
  ["Encryption missing on a live database", plan(rc("aws_db_instance.legacy", ["update"], db({ storage_encrypted: false }), db())), ["DB-ENCRYPT"]],
];

export function run() {
  let fixesOk = 0;
  let fixable = 0;
  const rows = CASES.map(([title, p, expected]) => {
    const got = [...new Set(review(p).findings.map((f) => f.rule))].sort();
    const want = [...expected].sort();
    const baselineBlocks = p.resource_changes.some((c) => c.change.actions.includes("delete"));
    const edits = draftFix(p);
    if (Object.keys(edits).length) {
      fixable++;
      if (verify(p, edits).accepted) fixesOk++;
    }
    return { case: title, expected: want, got, ok: got.join() === want.join(), baseline_ok: baselineBlocks === (want.length > 0) };
  });
  return {
    rows,
    total: rows.length,
    gate_correct: rows.filter((r) => r.ok).length,
    baseline_correct: rows.filter((r) => r.baseline_ok).length,
    fixes_ok: fixesOk,
    fixes_total: fixable,
  };
}

if (require.main === module) {
  const r = run();
  for (const row of r.rows) console.log(row.ok ? "ok  " : "FAIL", row.case, row.got);
  console.log(`${r.gate_correct}/${r.total} cases, ${r.fixes_ok}/${r.fixes_total} drafted fixes pass the re-check`);
  process.exit(r.gate_correct === r.total && r.fixes_ok === r.fixes_total ? 0 : 1);
}
