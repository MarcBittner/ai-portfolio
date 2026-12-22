export type Kind = "terraform" | "kubernetes" | "pipeline" | "migration" | "app";

export interface Rule {
  id: string;
  kind: Kind;
  title: string;
  impact: string;
  fix: string;
  theme: Theme;
  severity: "blocker" | "major";
  waivable: boolean;
  /** Matches one added line. */
  line?: RegExp;
  /** Flags the first added line matching `when` if no added line in the file matches `needs`. */
  when?: RegExp;
  needs?: RegExp;
}

export type Theme = "network and access" | "safe delivery" | "data safety" | "reliability";

export const RULES: Rule[] = [
  { id: "TF-01", kind: "terraform", theme: "network and access", severity: "blocker", waivable: false,
    title: "Admin or database port open to the internet", line: /cidr_blocks\s*=\s*\[\s*"0\.0\.0\.0\/0"/,
    impact: "Anyone on the internet can reach the port, and donor records sit behind it.",
    fix: "Allow only the application security group or the VPN range." },
  { id: "TF-02", kind: "terraform", theme: "network and access", severity: "blocker", waivable: false,
    title: "Wildcard IAM permission", line: /(actions?|Action)"?\s*[=:]\s*\[?\s*"\*"/,
    impact: "A leaked credential for this role can do anything in the account.",
    fix: "List the exact actions and resource ARNs the service calls." },
  { id: "TF-03", kind: "terraform", theme: "data safety", severity: "blocker", waivable: true,
    title: "Database can be destroyed without a snapshot", line: /(deletion_protection\s*=\s*false|skip_final_snapshot\s*=\s*true)/,
    impact: "One wrong apply removes the database with no way back.",
    fix: "Keep deletion_protection = true and skip_final_snapshot = false." },
  { id: "K8-01", kind: "kubernetes", theme: "safe delivery", severity: "major", waivable: true,
    title: "Image tag is not pinned", line: /image:\s*\S+:latest\b/,
    impact: "Rollback cannot return to a known build because latest has already moved.",
    fix: "Deploy the image by commit SHA or digest." },
  { id: "K8-02", kind: "kubernetes", theme: "reliability", severity: "major", waivable: true,
    title: "No readiness probe", when: /kind:\s*Deployment/, needs: /readinessProbe:/,
    impact: "Traffic reaches a pod before it can serve, so a rollout drops requests.",
    fix: "Add a readinessProbe on the health endpoint." },
  { id: "K8-03", kind: "kubernetes", theme: "reliability", severity: "major", waivable: true,
    title: "Single replica", line: /replicas:\s*1\s*$/,
    impact: "A node drain or a bad pod takes the service offline.",
    fix: "Run at least two replicas and add a PodDisruptionBudget." },
  { id: "CI-01", kind: "pipeline", theme: "network and access", severity: "blocker", waivable: false,
    title: "Long-lived cloud keys in the pipeline", line: /AWS_(SECRET_)?ACCESS_KEY(_ID)?\s*:/,
    impact: "A static key outlives the job and works from anywhere if it leaks.",
    fix: "Assume a role through OIDC with role-to-assume." },
  { id: "CI-02", kind: "pipeline", theme: "safe delivery", severity: "blocker", waivable: true,
    title: "Deploy does not wait for tests", when: /^\s*deploy:/, needs: /needs:\s*\[?.*test/,
    impact: "A failing build can reach production.",
    fix: "Add needs: [test] to the deploy job." },
  { id: "CI-03", kind: "pipeline", theme: "safe delivery", severity: "major", waivable: true,
    title: "No automatic rollback", when: /kubectl (apply|set image)|helm upgrade/, needs: /--atomic|rollout undo/,
    impact: "A bad release stays up until a person notices and reverts by hand.",
    fix: "Use helm upgrade --atomic, or run rollout undo when the rollout status check fails." },
  { id: "DB-01", kind: "migration", theme: "data safety", severity: "blocker", waivable: true,
    title: "Column dropped or renamed in the same release", line: /->(dropColumn|renameColumn)\(/,
    impact: "Old pods still read the column during the rollout and return errors, and a rollback cannot restore the data.",
    fix: "Expand then contract: add the new column, backfill, switch reads, drop in a later release." },
  { id: "DB-02", kind: "migration", theme: "data safety", severity: "major", waivable: true,
    title: "Required column with no default", line: /\$table->(string|integer|boolean|decimal|timestamp)\((?!.*->(nullable|default)\().*\);/,
    impact: "Inserts from the previous release fail while both versions are running.",
    fix: "Add ->nullable() or ->default(...), then tighten it after the rollout." },
  { id: "TS-01", kind: "app", theme: "network and access", severity: "blocker", waivable: false,
    title: "SQL built from input", line: /(query|execute)\(\s*`[^`]*\$\{/,
    impact: "A crafted value reads or changes other organisations' donations.",
    fix: "Pass the value as a bound parameter." },
  { id: "TS-02", kind: "app", theme: "reliability", severity: "major", waivable: true,
    title: "Database call inside a loop", when: /for\s*\(.*\bof\b/, needs: /IN \(\?\)|findMany|Promise\.all/,
    impact: "One page load becomes hundreds of queries and the database saturates on a busy day.",
    fix: "Fetch the rows in one query keyed by the list of ids." },
];

export function kindOf(path: string): Kind {
  if (path.endsWith(".tf")) return "terraform";
  if (path.startsWith(".github/")) return "pipeline";
  if (/\.ya?ml$/.test(path)) return "kubernetes";
  if (path.endsWith(".php")) return "migration";
  return "app";
}
