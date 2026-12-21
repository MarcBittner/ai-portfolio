# engineering-deployment-kit

The tool a forward-deployed engineer uses to get a parametric design engine working on a customer's real project. Three fictional customers (a hyperscale hall, a colocation build, a set of edge sites) each hand over a plain-text standards document, a CAD/BIM export and a project tracker with its own field names. The kit reads the standards, configures a sizing engine for the data hall, connects the CAD layers, the document numbering and the tracker, and either delivers the engineering package or holds it with a list of exactly what is open.

**Live:** https://engineering-deployment-kit.demo.tanglement.ai · fictional customers, nothing calls a language model.

## Try this (about 3 minutes)

1. **Hyperscale hall: read the standards and size it.** Every line of the standards document is either understood or reported. The engine sizes cooling (with heat derating at the design ambient), UPS modules, redundancy and generators. Three items are open: a CAD layer with no rule, and a BIM schedule short of the engine's cooling and UPS counts. They are written out in the tracker's own field names.
2. **Add the missing CAD layer rule.** A one-line mapping, not a code change. The layer item closes.
3. **Regenerate the BIM schedule and deliver.** The schedule now equals the engine's counts and the package is delivered.
4. **Edge sites: a standard the engine cannot model.** The document asks for 2N+1 power. The engine says so, holds the package and records the gap as a requirement for the product. It will not guess.
5. **Colocation build.** Another layer scheme, four-digit sequence numbers and another tracker; same engine, same connectors.

## Why it is built this way

- **Standards are data, not code.** A customer's standards document is parsed into engine parameters. A line that is not understood becomes an open item, never a silent default.
- **Nothing ships on a mismatch.** The model's equipment schedule is checked against what the engine requires, and layer names and document numbers against the customer's schemes.
- **Findings go where the customer works.** Open items are written as tracker entries with that customer's field names and due dates counted back from the deadline.
- **Field gaps become product requirements.** An unmodelled standard is a named finding, not a workaround.

## Run locally

```bash
cd projects/engineering-deployment-kit
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8031
./run.sh test && ./run.sh lint
```

## Technical details

Python 3.11, FastAPI, pydantic; the page is one static HTML file. `standards.py` is a rule-based extractor and the customer fixtures, `engine.py` the sizing functions (N, N+1, N+2, 2N; derating 1 % per degree C above 35 C; standard generator sizes), `connectors.py` the layer mapping, schedule reconciliation, document register and tracker payloads, `pipeline.py` the five stages. `POST /api/run` takes a customer, extra layer rules and an option to regenerate the schedule; `GET /health` for the host.
