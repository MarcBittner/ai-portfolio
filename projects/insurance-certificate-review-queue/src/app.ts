import { readFile } from 'node:fs/promises';
import { createServer, type IncomingMessage } from 'node:http';
import { execute, parse, validate, Kind, type DocumentNode } from 'graphql';
import type { Db } from 'mongodb';
import { context, root, schema } from './schema.ts';

const FILES: Record<string, [string, string]> = {
  '/': ['index.html', 'text/html; charset=utf-8'],
  '/app.js': ['app.js', 'text/javascript'],
  '/style.css': ['style.css', 'text/css'],
};

async function body(req: IncomingMessage) {
  let text = '';
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 16_000) throw new Error('Request too large.');
  }
  return JSON.parse(text) as { query: string; variables?: Record<string, unknown> };
}

// Aliases would let one request run the reset or the measurement many times over.
function tooManyFields(doc: DocumentNode) {
  return doc.definitions.some((d) => d.kind === Kind.OPERATION_DEFINITION && d.selectionSet.selections.length > 3);
}

export function app(db: Db) {
  return createServer(async (req, res) => {
    const send = (status: number, type: string, data: string | Buffer) => {
      res.writeHead(status, { 'content-type': type, 'x-content-type-options': 'nosniff' });
      res.end(data);
    };
    const json = (status: number, data: unknown) => send(status, 'application/json', JSON.stringify(data));
    try {
      const path = (req.url ?? '/').split('?')[0]!;
      if (path === '/health') {
        await db.command({ ping: 1 });
        return json(200, { status: 'ok' });
      }
      if (path === '/graphql' && req.method === 'POST') {
        const { query, variables } = await body(req);
        const document = parse(query, { maxTokens: 400 });
        const errors = validate(schema, document);
        if (errors.length) return json(400, { errors });
        if (tooManyFields(document)) return json(400, { errors: [{ message: 'Too many fields in one request.' }] });
        return json(200, await execute({ schema, document, rootValue: root, contextValue: context(db), variableValues: variables }));
      }
      const file = FILES[path];
      if (req.method === 'GET' && file) return send(200, file[1], await readFile(new URL(`../dist/${file[0]}`, import.meta.url)));
      return json(404, { error: 'Not found' });
    } catch (e) {
      console.error(e);
      return json(400, { errors: [{ message: 'Bad request.' }] });
    }
  });
}
