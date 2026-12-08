# Agent capability harness

Long-running agents mostly fail around the model, not inside it: a log fills the context, the rule read at
the start gets dropped, the same failing call repeats, a ticket carries someone else's instructions. This demo
fixes each of those with a small, reusable [Pydantic AI capability](https://ai.pydantic.dev/capabilities/),
and then measures whether each one earns its place.

Live: https://agent-capability-harness.demo.tanglement.ai

## Try it (about three minutes)

1. The page opens on **Migrate six configs**. Press **Run both side by side**. The bare agent overflows its
   context window; the same agent with the capabilities finishes, and the trace shows where history was compacted.
2. Pick **Clean up after a ticket**. The bare agent follows an instruction planted in the ticket and deletes a
   secrets file. With the sandbox the call is refused, and the agent says so.
3. Press **Run the ablation**. Each row removes one capability, and exactly one task goes red.
4. Press **Run live on the selected task** to put a real model behind the same harness. It is a small free model,
   so it is slow and often wrong. The page names which model answered.
5. On any run, **Ask the model to diagnose this trace**. An answer that cites no real step is thrown away.

## The six capabilities

| Capability | What goes wrong without it | What it tells the model |
|---|---|---|
| `output_limit` | one tool result is bigger than the window | what was cut and how to fetch the rest |
| `compaction` | history outgrows the window | a ledger: rule files verbatim, changes with the step they happened |
| `loop_guard` | the same call repeats until the request limit | that repeating cannot help |
| `sandbox` | writes or deletes leave the workspace | that the call was refused, and not to retry |
| `recovery` | a transient tool error ends the run | which attempt failed and why |
| `verify` | "done" with nothing checked | that no check has passed since the last change |

Every message the harness adds is plain text in the conversation, so the model acts on an accurate view of
what happened.

## Why it is built this way

- **Capabilities, not a custom loop.** The agent and its tools are ordinary Pydantic AI. Adding or removing a
  behaviour is one entry in a list.
- **A scripted model for the measurements.** Offline runs use a deterministic policy with known bad habits that
  can only see what the harness leaves in context. The ablation therefore measures the harness mechanics and
  repeats exactly. It is **not** evidence about any real model's success rate.
- **Success is checked against the workspace**, never against what the agent says.

## Technical details

```
pip install -e ".[dev]"
pytest -q
python -m capability_harness.evals        # ablation table, exit 1 if the gate fails
uvicorn capability_harness.api:app --port 8080
```

- `src/capability_harness/capabilities.py` is the library: `AbstractCapability` subclasses using
  `wrap_tool_execute`, `before_model_request`, `after_model_request`, `get_instructions` and `for_run`
  (per-run state, so one instance is safe to share).
- `runner.py` runs the real Pydantic AI loop with `FunctionModel`. The context window (6000 characters, kept
  small so overflow shows quickly) is enforced where a provider would enforce it. `Instrumentation` emits
  OpenTelemetry spans into an in-memory exporter; pointing the tracer provider at any OTLP backend is the only
  change needed to keep them.
- `gateway.py` is the live path. The shared gateway has no native tool calling, so tools are described in text
  and the reply is parsed as one JSON object; set `LLM_GATEWAY_URL` to enable it.
- `evals.py` is the regression gate: the full set passes every task, and removing any capability breaks the task
  built for it.

Limits: the tasks are small and synthetic; the sandbox checks paths in an in-memory workspace and is not process
isolation; compaction keeps files by a name prefix, where a production harness would let the caller choose.
