# Claims

- "Code decides the score and the ready status." | src/agent_arch_review/plan.py:115 | read build_plan, validate and generate; the live page gave 80, 24 and READY with the box unticked
- "The optional model writes only the summary text." | src/agent_arch_review/api.py:49 | ticked the box on the live page and pressed Analyze: only the summary line changed, labelled with the small fallback model
- "Its text is used only if it contains the score number. Otherwise a computed sentence is shown." | src/agent_arch_review/api.py:56 | read the branch; ./run.sh test, 19 passed
- "The patched file is checked, not the intention." | src/agent_arch_review/plan.py:133 | read generate: validate(c, yaml.safe_load(text))
- "A blocked file is labelled a draft." | src/agent_arch_review/static/index.html:75 | pressed 2 on the live page
- "Ready has a narrow meaning." | src/agent_arch_review/plan.py:100 | read validate; pressed 3 on the live page, READY with infrastructure items listed
- "It says no settings check still fails, and each failing agent or request-record check has a release gate." | src/agent_arch_review/plan.py:117 | read validate
- "The eval has a planted answer key." | src/agent_arch_review/evaluate.py:1 | ./run.sh eval in a copy; pressed 4 on the live page

- "Scores 20 checks, then lists each failure with an owner, a duration and a test that proves the fix" | src/agent_arch_review/assess.py:119 | the live page's validator line says it ran 20 checks
- "The new settings are written to YAML, read back and run through the same 20 checks." | src/agent_arch_review/plan.py:133 | read generate; live page: validator ran 20 checks on the generated file

## Not run
- nothing: the five Try it steps were run on the live address; setup, test, eval and demo were run in a copy

## Pictures
- pending, added by the picture program
