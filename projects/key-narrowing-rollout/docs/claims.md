# What the README says, where it is in the code, and what shows it

- "A thief cannot open a key with a dangerous call." | src/gateway/goback.ts:28 | npx vitest run going-back -t "delete production"; tried first with the page's own attacks on preview-bot and router-config, which did open the key before this rule
- "Deleting, routing, inviting, keys and audit export stay refused until a person decides, even when a job really changed." | src/gateway/goback.ts:8 src/control/rollout.ts:66 | npx vitest run going-back -t "by hand"
- "The whole operation is checked first." | src/gateway/handle.ts:78 | npx vitest run all-or-nothing
- "Going back does not need the control process." | src/gateway/goback.ts:35 | npx vitest run going-back: the control address in that test leads nowhere
- "History: 260,280 calls, made by running the callers through the same decision code with a fast clock." | src/callers/history.ts:13 | node dist/control.js --seed; the count is on the first screen
- "Press **Narrow the first key**. The key can do 158 things and did 8." | src/evidence.ts:111 | npx vitest run end-to-end -t "first screen"
- "Measured: in this container with one CPU on a busy machine, five visitors watching make 17 calls a second and use 285 MB." | src/control/server.ts:104 | docker run --cpus 1 --memory 512m, five visitors for 30 seconds on 2026-12-23, read from /api/state
- "The median decision takes 0.4 ms." | src/gateway/server.ts:138 | the same run; on the hosted copy 0 of 103 decisions took 5 ms or more while watching, and more during the attacks
