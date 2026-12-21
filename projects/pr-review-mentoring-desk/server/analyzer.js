const RULES = [
  { id: 'sql-concat', severity: 'blocker', test: (l) => /["'`]\s*(select|insert|update|delete)\b.*(["'`]\s*\+|\$\{)/i.test(l),
    message: 'SQL is built by string concatenation, so a crafted value can change the query.',
    advice: 'Use a parameterised query (`query("... WHERE id = $1", [id])`) and keep user input out of the SQL text.' },
  { id: 'secret-in-code', severity: 'blocker', test: (l) => /(api[_-]?key|secret|password|token)\s*[:=]\s*['"][^'"]{6,}['"]/i.test(l),
    message: 'A credential is written into the source file and will live forever in git history.',
    advice: 'Read it from the environment (`process.env.NAME`) and rotate the value that was committed.' },
  { id: 'sensitive-log', severity: 'blocker', test: (l) => /console\.(log|info|debug)\(.*(patient|email|ssn|diagnos|note|token)/i.test(l),
    message: 'A log line prints patient or session data; logs are retained and searchable by many people.',
    advice: 'Log ids and counts only, never the content of a message or a person\'s details.' },
  { id: 'unvalidated-body', severity: 'major', test: (l) => /req\.body\.\w+/.test(l),
    message: 'The request body is used without a visible validation step.',
    advice: 'Validate shape and types once at the route edge and return 400 with the failing field name.' },
  { id: 'floating-promise', severity: 'major', test: (l) => /\.then\(/.test(l) && !/\.catch\(/.test(l),
    message: 'A promise chain has no `.catch`, so a failure becomes an unhandled rejection and the request hangs.',
    advice: 'Use `async/await` inside try/catch (or pass the error to `next`) so the caller gets a clear 5xx.' },
  { id: 'console-leftover', severity: 'nit', test: (l) => /console\.log\(/.test(l),
    message: 'Debug output left in.', advice: 'Remove it or switch to the shared logger.' },
];

export function parseDiff(diff) {
  const files = [];
  let file = null;
  let line = 0;
  for (const raw of String(diff).split('\n')) {
    const f = raw.match(/^\+\+\+ b\/(.+)$/);
    if (f) { file = { path: f[1], added: [] }; files.push(file); continue; }
    const h = raw.match(/^@@ -\d+(?:,\d+)? \+(\d+)/);
    if (h) { line = Number(h[1]); continue; }
    if (!file || raw.startsWith('---')) continue;
    if (raw.startsWith('+')) { file.added.push({ line, text: raw.slice(1) }); line += 1; }
    else if (!raw.startsWith('-')) line += 1;
  }
  return files;
}

const isTest = (p) => /(^|\/)(tests?|__tests__)\/|\.(test|spec)\./.test(p);

export function analyze(diff) {
  const files = parseDiff(diff);
  const findings = [];
  for (const f of files) {
    for (const a of f.added) {
      for (const r of RULES) {
        if (r.test(a.text)) {
          findings.push({ id: `f${findings.length + 1}`, rule: r.id, severity: r.severity, file: f.path, line: a.line, code: a.text.trim(), message: r.message, advice: r.advice });
        }
      }
    }
  }
  const code = files.filter((f) => !isTest(f.path) && /\.(js|jsx|ts|tsx)$/.test(f.path));
  if (code.length && !files.some((f) => isTest(f.path))) {
    findings.push({ id: `f${findings.length + 1}`, rule: 'no-test', severity: 'major', file: code[0].path, line: code[0].added[0]?.line ?? 1, code: '',
      message: 'Behaviour changed but no test file is part of this change.', advice: 'Add a test that fails without this change and passes with it.' });
  }
  return { files: files.map((f) => ({ path: f.path, addedLines: f.added.length })), findings };
}

export function verdictFor(findings, comments) {
  const answered = new Set(comments.map((c) => c.findingId));
  const open = findings.filter((f) => (f.severity === 'blocker' || f.severity === 'major') && !answered.has(f.id));
  return { open: open.map((f) => f.id), canApprove: open.length === 0 };
}
