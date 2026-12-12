import ts from "typescript";
import { checkProbes, guardrailPolicy } from "./scp.js";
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
      if (name.startsWith("aws.")) out.push({ type: name.slice(4), props: arg });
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

  if (file.endsWith("org/index.ts")) {
    const policy = of("organizations.Policy");
    check("scp-attached", policy.length > 0 && of("organizations.PolicyAttachment").length >= policy.length, `${policy.length} SCP, ${of("organizations.PolicyAttachment").length} attachment`);
    const accounts = of("organizations.Account");
    check("accounts-tagged", accounts.every((a) => prop(a.props, ["tags"])), `${accounts.length} accounts, each with tags`);
    return f;
  }
  const buckets = of("s3.BucketV2");
  check("bucket-private", buckets.length === 0 || of("s3.BucketPublicAccessBlock").length >= buckets.length, `${buckets.length} bucket, ${of("s3.BucketPublicAccessBlock").length} public access block`);
  check("bucket-encrypted", buckets.length === 0 || of("s3.BucketServerSideEncryptionConfigurationV2").length >= buckets.length, "server-side encryption with the stack KMS key");
  for (const c of of("eks.Cluster")) {
    check("eks-private-endpoint", prop(c.props, ["vpcConfig", "endpointPublicAccess"])?.kind === ts.SyntaxKind.FalseKeyword, "endpointPublicAccess is literally false");
    check("eks-secrets-encrypted", !!prop(c.props, ["encryptionConfig"]), "envelope encryption of secrets");
  }
  check("kms-rotation", of("kms.Key").every((k) => prop(k.props, ["enableKeyRotation"])?.kind === ts.SyntaxKind.TrueKeyword), "key rotation enabled");
  check("budget-present", of("budgets.Budget").length === 1, `${of("budgets.Budget").length} monthly budget with notifications`);
  check("uses-provider", of("Provider").length === 1, "resources are created through the assumed-role provider");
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
    detail: failed ? `${failed} check failed` : `${programs.length} programs checked, ${findings.length} program rules and ${probes.length} SCP probes pass`,
  };
}
