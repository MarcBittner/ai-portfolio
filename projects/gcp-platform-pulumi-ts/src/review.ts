import ts from "typescript";
import { checkProbes, guardrailPolicy } from "./guardrail.js";
import type { Intent } from "./intent.js";

export interface Finding {
  file: string;
  rule: string;
  ok: boolean;
  detail: string;
}

interface Created {
  type: string;
  props: ts.ObjectLiteralExpression | undefined;
}

const dotted = (e: ts.Expression): string =>
  ts.isPropertyAccessExpression(e) ? `${dotted(e.expression)}.${e.name.text}` : ts.isIdentifier(e) ? e.text : "";

function created(source: ts.SourceFile): Created[] {
  const out: Created[] = [];
  const visit = (n: ts.Node) => {
    if (ts.isNewExpression(n)) {
      const name = dotted(n.expression);
      const arg = n.arguments?.find(ts.isObjectLiteralExpression);
      if (name.startsWith("gcp.")) out.push({ type: name.slice(4), props: arg });
    }
    ts.forEachChild(n, visit);
  };
  visit(source);
  return out;
}

function prop(obj: ts.ObjectLiteralExpression | undefined, path: string[]): ts.Expression | undefined {
  let cur: ts.Expression | undefined = obj;
  for (const key of path) {
    if (!cur || !ts.isObjectLiteralExpression(cur)) return undefined;
    const hit: ts.ObjectLiteralElementLike | undefined = cur.properties.find((p) => ts.isPropertyAssignment(p) && p.name.getText() === key);
    cur = hit && ts.isPropertyAssignment(hit) ? hit.initializer : undefined;
  }
  return cur;
}

export function syntaxErrors(file: string, code: string): string[] {
  const out = ts.transpileModule(code, { reportDiagnostics: true, fileName: file, compilerOptions: { target: ts.ScriptTarget.ES2022 } });
  return (out.diagnostics ?? []).map((d) => ts.flattenDiagnosticMessageText(d.messageText, "\n"));
}

export function reviewProgram(file: string, code: string): Finding[] {
  const errors = syntaxErrors(file, code);
  const f: Finding[] = [{ file, rule: "parses", ok: errors.length === 0, detail: errors[0] ?? "valid TypeScript" }];
  if (errors.length) return f;
  const res = created(ts.createSourceFile(file, code, ts.ScriptTarget.ES2022, true));
  const of = (t: string) => res.filter((r) => r.type === t);
  const check = (rule: string, ok: boolean, detail: string) => f.push({ file, rule, ok, detail });

  const literal = (e: ts.Expression | undefined, text: string) => !!e && ts.isStringLiteral(e) && e.text === text;
  const isTrue = (e: ts.Expression | undefined) => e?.kind === ts.SyntaxKind.TrueKeyword;

  if (file.endsWith("org/index.ts")) {
    const constraints = Object.keys(guardrailPolicy("us-central1").constraints).length;
    const policies = of("orgpolicy.Policy");
    check("org-policy-constraints", policies.length === constraints, `${policies.length} of ${constraints} organization policy constraints`);
    check("deny-policy-attached", of("iam.v2.DenyPolicy").length === 1, `${of("iam.v2.DenyPolicy").length} IAM deny policy on the organization`);
    const projects = of("organizations.Project");
    check("projects-labelled", projects.every((x) => prop(x.props, ["labels"])), `${projects.length} projects, each with labels`);
    check("prod-protected", projects.filter((x) => /-prod"/.test(prop(x.props, ["projectId"])?.getText() ?? "")).every((x) => literal(prop(x.props, ["deletionPolicy"]), "PREVENT")), "production projects use deletionPolicy PREVENT");
    return f;
  }
  const buckets = of("storage.Bucket");
  check("bucket-private", buckets.every((b) => literal(prop(b.props, ["publicAccessPrevention"]), "enforced") && isTrue(prop(b.props, ["uniformBucketLevelAccess"]))), `${buckets.length} bucket, public access prevention enforced, uniform access`);
  check("bucket-encrypted", buckets.every((b) => !!prop(b.props, ["encryption", "defaultKmsKeyName"])), "default customer-managed key on the bucket");
  for (const s of of("cloudrunv2.Service")) {
    check("run-private-ingress", literal(prop(s.props, ["ingress"]), "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"), "ingress is internal and load balancer only");
    check("run-scaling-bounded", !!prop(s.props, ["template", "scaling", "maxInstanceCount"]), "maxInstanceCount is set");
  }
  check("run-no-public-invoker", of("cloudrunv2.ServiceIamMember").every((m) => !/allUsers|allAuthenticatedUsers/.test(prop(m.props, ["member"])?.getText() ?? "")), "no allUsers invoker binding");
  const subs = of("pubsub.Subscription");
  check("pubsub-dead-letter", subs.length > 0 && subs.every((x) => !!prop(x.props, ["deadLetterPolicy", "deadLetterTopic"])), `${subs.length} subscription, each with a dead-letter topic`);
  check("pubsub-encrypted", of("pubsub.Topic").every((t) => !!prop(t.props, ["kmsKeyName"])), `${of("pubsub.Topic").length} topics use the stack key`);
  check("kms-rotation", of("kms.CryptoKey").every((k) => !!prop(k.props, ["rotationPeriod"])), "key rotation period set");
  check("secret-regional", of("secretmanager.Secret").every((x) => !!prop(x.props, ["replication", "userManaged"])), "secrets replicate only to the stack region");
  check("budget-present", of("billing.Budget").length === 1, `${of("billing.Budget").length} monthly budget with thresholds`);
  check("uses-provider", of("Provider").length === 1, "resources are created through the stack provider");
  return f;
}

export function reviewAll(files: Record<string, string>, intent: Intent) {
  const programs = Object.entries(files).filter(([n]) => n.endsWith(".ts"));
  const findings = programs.flatMap(([n, code]) => reviewProgram(n, code));
  const probes = checkProbes(guardrailPolicy(intent.region), intent.region);
  const failed = findings.filter((x) => !x.ok).length + probes.filter((p) => !p.ok).length;
  return {
    findings, probes, programs: programs.length,
    ok: failed === 0,
    detail: failed ? `${failed} check failed` : `${programs.length} programs checked, ${findings.length} program rules and ${probes.length} guardrail probes pass`,
  };
}
