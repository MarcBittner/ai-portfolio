# design-to-code-agent

A design page built from real React components, and an agent that edits it from a plain-language
request. The agent does not rewrite the file. It proposes small, checked edits to the component
tree, shows the code diff and a before/after preview, and a person accepts or rejects each edit.
Every accepted edit can be undone, and every step is written to a tamper-evident audit log.

Live demo: https://design-to-code.demo.tanglement.ai  (see [Technical details](#technical-details) to run it yourself).
The sample page, its owners and its prices are made up.

## Try it (about three minutes)

1. Open the page. A sample landing page with three pricing cards is already loaded, and the
   **Designer** seat is selected.
2. **Edit.** Press the first guided prompt, *make the main call to action larger and say
   "Start free trial"*. Two edits appear with a code diff and an after-preview. Untick one and watch
   the diff shrink, apply the rest, then press **Undo last change**: the source is byte-identical to
   the start.
3. **Add.** Press the second prompt, *add a "Most popular" badge to the Pro card*. A new component is
   inserted under the Pro plan with a fresh id. Reject it and nothing changes.
4. **Blocked.** Press the third prompt, *change the checkout button to red*. The checkout belongs to
   engineering and red is not a colour in the design system, so the edit is shown as blocked with
   the reason. Switch the seat to **Engineer** and ask *make the pay button secondary*: it goes through.
5. Open the **Audit log** tab (every proposal and decision, hash-chained) and the **Eval** tab
   (per-class numbers for the planner, with a regression gate).

The planner selector chooses who proposes the edits: a language model through the shared free
gateway, or the instant offline rules. The page prints which tier answered. When only the small CPU
model is available it says so, and a prompt can take 20 to 40 seconds.

## Why it is built this way

- **The model proposes, code decides.** The model returns operations (`set_prop`, `set_text`,
  `insert`, `remove`) as JSON. Each one is checked against the design system: known component, known
  prop, allowed value, allowed nesting, node-count limit, no markup characters in text. Anything
  that fails is shown as blocked and never applied. If the model's reply fails validation, one repair
  round sends the validator's messages back to it.
- **Edits are structural, not text patches.** The page source is parsed into a tree, edited by node
  id and printed back, so an edit cannot produce broken JSX or touch anything it did not name.
- **Ownership is a permission, not a suggestion.** A node marked `owner="engineering"` (and
  everything under it) cannot be changed from the Designer seat, whatever the model says. A model
  reply that tries to rewrite the checkout is blocked exactly like a human would be.
- **Reviewable and reversible.** Per-change checkboxes, a live diff, undo, and an audit log where
  each entry carries the hash of the one before it.
- **Honest about the model.** The planner falls back to the rules planner if the gateway is down,
  over its limit, or returns something unusable, and the page says so.

## Technical details

- Stack: Python 3.11, FastAPI, a static single-page UI, no database. State is per browser session,
  in memory, capped at 300 sessions. The preview is HTML rendered by the server and shown in a
  sandboxed iframe with scripts disabled.
- Source model: a small JSX subset (`jsx.py`): elements, string, number and boolean props, text.
  Expressions are rejected at parse time. The sample round-trips byte for byte.
- Design system: `schema.py` lists components, props with value types and enums, allowed children.
  `ops.py` applies one operation to a copy of the tree and returns a result code
  (`locked`, `unknown_prop`, `bad_value`, `bad_nesting`, ...).
- Planners: `planner.py`. Rules planner: clause splitting that protects quoted text, target
  resolution by alias and token overlap (ambiguous targets abstain with a note), then intent
  patterns. Model planner: the gateway at `LLM_GATEWAY_URL` (default the shared gateway), with
  the design system and examples in the system prompt and the page outline in the user prompt.
  `DESIGN_PLANNER=rules` disables model calls.
- Eval: `python -m design_to_code_agent.evaluate` runs 29 labelled prompts offline and prints
  accuracy per class (edit, insert, remove, multi, boundary, abstain, paraphrase). A case passes
  only when the set of operations that would actually be applied, and the set of block codes, both
  match exactly. The first six classes were written together with the rules, so they are a
  regression gate, not a quality claim. The paraphrase class was written afterwards and the rules
  planner misses some of it; its gate is set at the measured floor.
- Limits to know: the 3B fallback model gets simple requests right and some wrong; the rules
  planner knows a fixed vocabulary; there is no multi-user sync and no persistence.
- Run locally: `pip install -e ".[dev]"`, then `uvicorn design_to_code_agent.api:app` and `pytest`.
  Container: `docker build -t design-to-code-agent .`, listens on `$PORT`, `GET /health`.
- Tests: `tests/` covers the parser, every blocked-operation code, the designer/engineer boundary,
  undo and partial accept, the audit chain, the model-reply validation and repair path (with the
  gateway stubbed), isolation between sessions, and the eval gate.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
