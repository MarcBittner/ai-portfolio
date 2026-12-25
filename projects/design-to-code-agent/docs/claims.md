# Claims

- "The model proposes, code decides." | src/design_to_code_agent/ops.py:99 | ran rules and fake model plans; blocked items were not applied
- "The Designer seat is refused engineering's parts." | src/design_to_code_agent/ops.py:111 | designer: red pay button, delete checkout, badge in footer all locked
- "An edit proposed from that seat to a part owned by engineering, or inside one, is blocked." | src/design_to_code_agent/ops.py:69 | same runs; badge into the footer text was locked
- "The limit: the seat is a switch anyone can flip, and Undo last change and Reset sample do not check it, so a designer can undo an engineer's edit." | src/design_to_code_agent/workspace.py:155 | accepted an engineer edit, then undo with role designer returned undone true
- "Edits change a tree, not the text." | src/design_to_code_agent/ops.py:104 | accept then undo returned the sample byte for byte
- "Eval: 29 labelled prompts in seven classes." | src/design_to_code_agent/evalset.py:29 | ran the evaluate module: class sizes add to 29
- "The rules were written together with six of the classes, so those guard against regressions and do not measure quality." | src/design_to_code_agent/evaluate.py:13 | from the gate table and the earlier README; not provable from code
- "A failed one is not applied." | src/design_to_code_agent/workspace.py:90 | "Change the checkout button to red" gave a blocked item and an empty diff
- "The log flags a plain edit to an entry." | src/design_to_code_agent/workspace.py:72 | changed an entry's role: chain check false
- "The hash has no key, so a redone hash, a deleted newest entry or a changed time can pass." | src/design_to_code_agent/workspace.py:69 | a changed time passed; a reader redid a hash and removed the last entry
- "A failed model call can fall back to rules." | src/design_to_code_agent/planner.py:361 | the reader ran HTTP 500, HTTP 429 and a refused connection: rules plan with a note
- "A dropped connection, empty content or an empty list of choices can make the request fail." | src/design_to_code_agent/gateway.py:41 | fake {"choices":[]} and null content returned HTTP 500

## Not run

- A real gateway call from a local run: the printed command turns it off.

## Pictures

pending

## Unsure

none
