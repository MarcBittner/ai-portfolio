# api-contract-gate

When many teams build on one API, a small edit to the contract can break callers nobody asked. This gate answers
"what breaks, for whom, and how do we ship it anyway?" before the change merges.

Live: https://api-contract-gate.demo.tanglement.ai (fictional database-service API and teams)

## Try it (about 3 minutes)

1. The page opens on a proposed change that renames a field and makes another required. It is blocked: you see each
   contract change and the exact line in two teams' TypeScript that no longer compiles.
2. Press **Ask the model for a repair plan**. Where there is more than one safe way to keep old callers working, the
   model picks one. The same gate then runs on the repaired spec. Load it into the editor to see it pass.
3. Press **Draft the migration notice** for the message to the affected teams.
4. Look at what is generated from the spec: a typed client, a gateway route table and tool definitions for AI agents.
5. Try the other two samples, or edit the spec yourself.

## Why it is built this way

- **Code decides.** Breaking or safe comes from a contract diff that knows requests from responses, and from the real
  TypeScript compiler. No model is asked whether something breaks.
- **The model proposes, code checks.** It may only choose from repairs that are valid for that change. Anything else
  is dropped and a fixed rule chooses, and the table says which of the two chose.
- **The notice is checked too.** A draft that names an unaffected team, leaves out an affected one or invents a date
  is replaced by a template.
- **Compiling is not enough.** A tightened auth scope or a newly narrowed enum can compile cleanly and still fail in
  production, so the diff and the compiler are both required.

## Technical details

TypeScript on Node 22, `node:http`, no framework. Dependencies: `typescript` (used at runtime to compile callers)
and `yaml`.

```
npm ci && npm test        # unit tests
npm run eval              # labelled edits, per class; exits 1 on any miss
npm run build && npm start   # http://localhost:8080
node dist/src/cli.js samples/base.yaml samples/rename-and-require.yaml   # CI gate: exit 0 pass, 1 block, 2 bad input
```

| File | Role |
|---|---|
| `src/spec.ts` | OpenAPI subset loader; rejects names that could inject code into generated output |
| `src/diff.ts` | direction-aware breaking-change rules and API standard lint |
| `src/codegen.ts` | client, gateway routes, agent tool definitions |
| `src/compile.ts` | in-memory type check of each caller; nothing is executed |
| `src/repair.ts` | expand-then-contract repairs, model choice validation, notice checks |

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to enable the model; without it built-in rules
answer and the page says so. The page shows which model tier replied.

Limits: the loader reads JSON bodies, path and query parameters, `$ref`, enums and arrays. It does not read
`oneOf`/`allOf`, headers or non-JSON content, and ignores them. The eval set was written alongside the rules, so it
is a regression gate, not an independent accuracy measure.
