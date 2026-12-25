# Claims: coding-agent-workspace-harness

- "Deleting and pushing wait for a person." | internal/tools/tools.go:37 | Live: Risky action stopped before delete_file, then again before git_push. ./run.sh eval approval_gate 8/8.
- "The two tools are marked as needing approval, and approving or rejecting the same step again is answered with status 409." | internal/server/server.go:184 | ./run.sh test passed (server tests); read the switch.
- "Some hostile text is withheld." | internal/guard/guard.go:11 | Live: Hostile document showed blocked (override-instructions). ./run.sh eval injection_guard 12/12.
- "Successful tool output is scanned by six patterns." | internal/guard/guard.go:11 | Counted the rules slice: 6.
- "A resumed run does not commit or push twice." | internal/engine/engine.go:339 | Live: Crash and resume, pressed Resume, three commits, none repeated. eval resume_idempotent 16/16.
- "The eval crashes a run at steps 0 to 7, before and after the effect, and compares the end state." | internal/eval/eval.go:179 | ./run.sh eval: 16/16.
- "The offline policy is a script that looks for three fixed phrases in its prompt, and offline runs are labelled as using no model." | internal/provider/provider.go:67 | Read the three strings.Contains lines; the second reader reworded R1 and the gate failed.
- "A written file is capped at 8000 characters by the tool." | internal/tools/tools.go:34 | Read.
- "Known fault: a live model that repeats a call whose argument is not text can crash the server." | internal/tools/tools.go:105 | Second reader reproduced the panic with a fake model.
- "Calls are checked before they run." | internal/tools/tools.go:55 | ./run.sh eval schema_validation 9/9 and path_confinement 8/8.
- "The eval grades a stand-in." | internal/eval/eval.go:50 | Read: the eval's engine has no gateway. Live: Delete rule R1 then Run eval gave gate FAIL on agent_ignores_injected_text.
- "Live model limits: two live-model requests per visitor per hour and four model attempts per run, failed ones included." | internal/server/server.go:34 | Read; not run.
- "Context: older tool results are compacted to keep an estimated 1500 tokens." | internal/engine/engine.go:67 | Read; ./run.sh eval context_budget 3/3.

## Not run
- The live model option: not run, no gateway locally and not tried on the live address.

## Pictures
Pending.

## Unsure
Nothing.
