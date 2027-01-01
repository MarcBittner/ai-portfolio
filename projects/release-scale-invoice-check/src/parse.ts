import { ApexErrorListener, ApexParserFactory, type ApexParser } from '@apexdevtools/apex-parser';
import { CannotCheck } from './errors.js';

class FirstError extends ApexErrorListener {
  first?: { line: number; message: string };
  apexSyntaxError(line: number, _column: number, message: string) { this.first ??= { line, message }; }
}

export function parse<T>(text: string, rule: (p: ApexParser) => T): { tree: T; error?: { line: number; message: string } } {
  const listener = new FirstError();
  const { parser } = ApexParserFactory.createLexerAndParser(text, listener);
  const tree = rule(parser);
  const next = parser.getTokenStream().LT(1);
  if (!listener.first && next && next.type !== -1) listener.first = { line: next.line, message: `unexpected '${next.text}'` };
  return { tree, error: listener.first };
}

export function parseClass(source: string) {
  const { tree, error } = parse(source, (p) => p.compilationUnit());
  if (error) throw new CannotCheck(`Line ${error.line}: this does not parse (${error.message.replace(/ expecting \{[\s\S]*/, '').slice(0, 160)}).`, error.line);
  return tree;
}
