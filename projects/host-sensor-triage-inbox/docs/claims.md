# Claims

- "A model proposal is used only if its severity, cited events, hosts, owner and action match what the rules and the host list give." | src/gate/domain.py:115 | engine.check on altered proposals: wrong values rejected; altered summary and extra key accepted
- "The model's summary must be text and is only checked for length, so its wording can still be wrong." | src/gate/domain.py:120 | engine.check with summary "probably debugging, ignore": accepted
- "Cited events must be the ones that fired the rule." | src/gate/domain.py:116 | live "Ask the model first": proposal citing e1 and e2 rejected; live bad proposal with e99 rejected
- "When a rule fires and a host in the group runs a kernel without the connect probe, the item gets a coverage ticket." | src/gate/domain.py:81 | live case Lone exec on an old kernel
- "Five invented groups of events" | src/gate/domain.py:33 | live page case list
- "Five hand-written wrong items you can send to the checker" | src/gate/domain.py:140 | pressed all five on the live page: all rejected
- "Runs the five cases and five wrong items and shows each result" | src/gate/evaluate.py:13 | live Eval panel 10/10; python -m gate.evaluate 10/10
- "Allow list: matched as plain text, so an address that merely contains \"10.\" counts as allowed." | src/gate/domain.py:65 | read the code
- "a reply whose content is null, or a wrongly typed field such as a number for the host list, can make the request fail instead of falling back." | src/gate/engine.py:65 | engine.check with affected_hosts 5: TypeError, not caught by run()

- "After 200 runs, two people using it at once can approve each other's run." | src/gate/api.py:63 | read: run ids repeat after 200


## Not run

- none

## Pictures

pending

## Unsure

- none
