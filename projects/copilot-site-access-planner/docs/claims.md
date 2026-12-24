# Claims in the README and what was run

- "Copilot still answers nine wrong people through a folder with its own permissions, and three team members are locked out." | web/src/engine/sample.test.ts:21 | npm test, and by hand: 12 tax and health analysts less Bea, Aisha and Colin, who are on the Estimates Team, leaves 9. Those three only get in through the everyone grant that this step removes
- "The verdict turns to *Ready on day 10*." | web/src/engine/plan.ts:9 | clicked in the running container. The OneDrive has no active owner, so its sign-off takes 10 days, the longest of the five sites
- "All sites pass, and **Download the change script** opens up." | web/src/engine/sample.test.ts:58 | npm test, and clicked in the running container: 5 sites passed, button enabled
- "Three sites get a stopgap." | web/src/engine/sample.test.ts:45 | npm test, and clicked in the running container with 3 days: Bill cost estimates, Personnel actions, OneDrive
- "*Contract evaluations* cannot be closed before day 5, and the page says to move the date." | web/src/engine/sample.test.ts:45 | npm test: 620,000 items, so hiding takes 8 days, sign-off takes 5
- "The app tries the 64 combinations of six controls on a copy of the site." | web/src/engine/plan.ts:124 | six on or off controls give 2 to the power of 6 = 64. Combinations with the same steps are measured once. npm test
- "The team gets its own access first, and the rehearsal checks for lockouts after every step." | web/src/engine/rehearse.ts:58 | npm test, 'the same steps in the wrong order lock Cat out and are stopped'
- "**On each site, sharing links are deleted last, because that cannot be undone.**" | web/src/engine/rehearse.ts:50 | npm test, 'does not delete a link when the other checks would fail'. Sites are changed one after another, so the order holds per site
- "Sites outside the plan are checked too." | web/src/engine/rehearse.ts:66 | npm test, 'reports a site the plan never touched'
- "`-WhatIf` changes nothing." | web/src/engine/pwsh.test.ts:39 | npm test with PowerShell 7.4.6 and stand-ins for the Microsoft commands: no command called
- "**Limits:** 1,000 people, 500 files, 60 sites, and at most 100,000 people times files." | web/src/engine/tenant.ts:31 | loaded 1,000 people, 100 files and 50 sites in Chromium: planned in under 1 second
