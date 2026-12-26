# Claims in the README and where they are proven

- "The page opens on Sleep app and says not to switch it on: 33 of 52 values would go out without the right to." | tests/rules.test.ts:14 | counted by hand per wish (6+4+3+4+5+3+8), then `npm test`
- "With a server that only skips repeats, the banner stays red." | tests/rules.test.ts:86 | `npm test`, and the browser walk with `only skips repeats`
- "The attempt is saved under a lock on the patient before the request leaves, so a withdrawal in the same moment still finds it." | tests/desk.test.ts:77 | `npm test`: the withdrawal is made while the request is on its way
