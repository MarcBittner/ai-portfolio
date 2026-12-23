import { ApexParserFactory } from '@apexdevtools/apex-parser';

export const MAX_SOURCE = 20000;
const LOOPS = ['ForStatementContext', 'WhileStatementContext', 'DoWhileStatementContext'];
const DML = ['InsertStatementContext', 'UpdateStatementContext', 'DeleteStatementContext', 'UpsertStatementContext', 'UndeleteStatementContext', 'MergeStatementContext'];
const QUERY = ['SoqlLiteralContext', 'SoslLiteralContext'];
const ID_LITERAL = /^'(001|003|005|006|012|00D|00e|00G|01t|01s|0Q0|801)[A-Za-z0-9]{12}([A-Za-z0-9]{3})?'$/;

const RULES = {
  parse: ['Blocker', 'This does not parse', 'Fix the syntax before review.'],
  queryInLoop: ['Blocker', 'Query inside a loop', 'Collect the Ids first, query once, then look rows up in a Map.'],
  dmlInLoop: ['Blocker', 'DML inside a loop', 'Add records to a List in the loop and write the list once after it.'],
  calloutInLoop: ['Blocker', 'Callout inside a loop', 'Publish a platform event and let one asynchronous handler call out.'],
  sharing: ['Blocker', 'Class does not declare sharing', 'Write "with sharing", or "inherited sharing" and say why in the class.'],
  hardId: ['Fix', 'Record Id written into the code', 'Ids differ between orgs and sandboxes. Look it up by developer name or custom metadata.'],
  emptyCatch: ['Fix', 'Error is caught and dropped', 'Log it to an error object or rethrow. A silent failure never reaches support.'],
  seeAllData: ['Fix', 'Test reads real org data', 'Create the records the test needs and remove SeeAllData.'],
};

const kind = (node) => node.constructor.name;

export function review(source) {
  if (source.length > MAX_SOURCE) throw new RangeError('That file is too large to review here.');
  const isTrigger = /^\s*(\/\*[\s\S]*?\*\/\s*|\/\/.*\n\s*)*trigger\b/i.test(source);
  const errors = [];
  const parser = ApexParserFactory.createParser(source);
  parser.removeErrorListeners();
  parser.addErrorListener({
    syntaxError: (_r, _s, line, _c, message) => errors.push({ line, message }),
    reportAmbiguity() {},
    reportAttemptingFullContext() {},
    reportContextSensitivity() {},
  });
  const tree = isTrigger ? parser.triggerUnit() : parser.compilationUnit();

  const found = [];
  const lines = source.split('\n');
  const add = (rule, line, detail) => {
    if (found.some((f) => f.rule === rule && f.line === line)) return;
    const [severity, title, fix] = RULES[rule];
    found.push({ id: `${rule}-${line}`, rule, severity, title, fix, line, code: detail ?? (lines[line - 1] ?? '').trim() });
  };
  if (errors.length) add('parse', errors[0].line, errors[0].message);

  const walk = (node, loopDepth) => {
    if (!node || !node.start) return;
    const name = kind(node);
    const line = node.start.line;
    if (loopDepth) {
      if (QUERY.includes(name)) add('queryInLoop', line);
      if (DML.includes(name)) add('dmlInLoop', line);
      if (name === 'DotExpressionContext' && /(^|\.)(http|h)\.send\(|new ?Http\(\)\.send\(/i.test(node.getText())) add('calloutInLoop', line);
      if (/ExpressionContext$/.test(name) && /^Database\.(query|insert|update|delete|upsert)\(/i.test(node.getText())) {
        add(/^Database\.query/i.test(node.getText()) ? 'queryInLoop' : 'dmlInLoop', line);
      }
    }
    if (name === 'TypeDeclarationContext' && node.classDeclaration?.()) {
      const modifiers = (node.modifier_list?.() ?? []).map((m) => m.getText().toLowerCase());
      const isException = /extends\w*Exception\{/.test(node.classDeclaration().getText());
      if (!isException && !modifiers.some((m) => m.endsWith('sharing') || m.startsWith('@istest'))) add('sharing', node.classDeclaration().start.line);
      if (modifiers.some((m) => m.includes('seealldata=true'))) add('seeAllData', line);
    }
    if (name === 'CatchClauseContext' && node.block().getText() === '{}') add('emptyCatch', line);
    if (name === 'LiteralContext' && ID_LITERAL.test(node.getText())) add('hardId', line);

    const children = node.children ?? [];
    if (LOOPS.includes(name)) {
      // A for-each query in the loop header runs once, so only the body counts.
      for (const child of children) walk(child, loopDepth + (kind(child) === 'StatementContext' ? 1 : 0));
      return;
    }
    for (const child of children) walk(child, loopDepth);
  };
  walk(tree, 0);
  found.sort((a, b) => a.line - b.line);

  const blockers = found.filter((f) => f.severity === 'Blocker').length;
  const limits = [];
  if (found.some((f) => f.rule === 'queryInLoop')) limits.push('A data load of 200 records would run at least 200 queries. The limit in one transaction is 100.');
  if (found.some((f) => f.rule === 'dmlInLoop')) limits.push('A data load of 200 records would run at least 200 DML statements. The limit in one transaction is 150.');
  const verdict = blockers ? 'Send back to the partner' : found.length ? 'Return with fixes' : 'Ready for human review';
  return { verdict, blockers, findings: found, limits };
}
