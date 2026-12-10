# Code-synced part modeler

A small CAD app in the browser where the part is a program. Edit the code, click the 3D view, or ask for a change in plain words, and all of them stay in step.

**Live demo:** https://code-synced-part-modeler.demo.tanglement.ai

![The 3D view marked stale after the guard is turned off](docs/screenshot.png)

The hard part of a code-driven modeling tool is not drawing the shapes. It is keeping the editor, the 3D view and the project files agreeing while the engine is still working on something you typed a second ago.

- **Click a shape, see its line.** Selection works both ways: the 3D view highlights the code, and the cursor highlights the shape.
- **Dialogs write code.** Changing a number in the panel rewrites that one value in the source. Comments, spacing and variable names survive.
- **Late replies cannot win.** Every run has a revision number, and a reply older than the newest request is dropped.
- **Broken code does not blank the screen.** The last model that ran stays up, with the error underlined.
- **A request is a proposal.** The planner (rules, or a small free model) suggests one edit. Code checks it, and nothing changes until you press Apply.

## Try it (about three minutes)

1. Open the live demo. Click the round boss in the middle of the part and watch its line light up.
2. Change its radius in the panel and look at the code.
3. Press **Send 3 fast edits, slowest first**. The replies log shows the two late ones being dropped.
4. Tick **turn the stale-reply guard off** and press it again. An old model overwrites the new one and the bar turns red. This is the bug the guard exists for.
5. Under **Ask for a change**, pick *make the boss 20 tall*, press **Propose**, then **Apply**. Then try the planted instruction and see it refused.

## Run it

```bash
npm ci
npm test
npm run eval          # planner scores per class
npm run build && npm start
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the live model. Without it the rules planner answers.

## Technical details

TypeScript throughout: React, CodeMirror 6, three.js (WebGL), a Web Worker as the engine, and a Node HTTP server with no runtime dependencies.

| File | What it does |
|---|---|
| `src/lang.ts` | Tokenizer, parser with source ranges, and evaluator for a small modeling language |
| `src/codemod.ts` | Turns an edit into one text splice found through the syntax tree, then re-runs the result before accepting it |
| `src/sync.ts` | Revision tracking per file: what may change the screen, what is dropped, last good model |
| `src/planner.ts` | Request to edit, by rules or from a model reply that is validated |
| `web/viewport.ts` | WebGL scene, picking by ray cast, geometry rebuilt only for shapes whose values changed |
| `web/editor.ts` | CodeMirror 6 with selection and error decorations, one editor state per file |
| `web/worker.ts` | Runs programs off the main thread and replies after a chosen delay, standing in for a remote engine |

**Why a switch that breaks it.** Ordering bugs are hard to see in a review. With the guard off, the same three edits reliably show the failure, and a test pins both behaviors.

**Model checks.** A model reply must be one JSON edit that names an existing shape and parameter, uses a number that appears in the request, and leaves the program runnable.

**What the scores mean.** The 12 planner cases and the rules were written together, so they guard against regressions; they do not measure accuracy on unseen requests.

**Limits.** Shapes are boxes and cylinders, and holes are drawn as dark cylinders instead of being subtracted from the solid. There is no B-rep kernel. The engine delay is simulated. Edits live in the browser tab and reset on reload.
