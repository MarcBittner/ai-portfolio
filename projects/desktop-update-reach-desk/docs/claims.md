# Claims in the README and what was run

Paths start at this folder. `npm test` in `web` runs every test named here.

- "Read the Windows 1.9.0 panel: Hold, 0 of 539 copies would update." | web/tests/reach.test.ts:11 | "stops every Windows copy"; by hand: 412 + 96 + 31 = 539, and the SHA-512 of the installer is not the one in latest.yml. Walked in the container
- "The installer was signed after latest.yml was written." | web/tests/reach.test.ts:11 | by hand in Python: cut off the certificate table, zero its pointer and the checksum, drop 2 padding bytes; the SHA-512 is then the one in latest.yml
- "Now 31 copies update, but 508 are Locked out." | web/tests/reach.test.ts:29 | "the corrected feed uncovers the second fault"; by hand: 412 + 96 = 508 rows name the old company, 31 name none
- "The advice becomes a 40 day wait that loses 10 copies." | web/tests/bridge.test.ts:21 | by hand: 412 * 0.38^(d/7) + 96 * 0.65^(d/7) is 10.59 for d = 39 and 9.82 for d = 40
- "Set Old certificate signs until to a day before the release: no bridge is possible now, and the Windows panel says Go without 508." | web/tests/bridge.test.ts:155 | "publishes without the locked-out copies when that is the advice"; walked in the container
- "Version 1.8.5, signed with the old certificate, carries all 539 copies to 1.9.0." | web/tests/bridge.test.ts:61 | "brings all 539 Windows copies to 1.9.0 in two steps"; walked in the container
- "The rehearsal drops to 0 of 539 and says where the copies stop." | web/tests/bridge.test.ts:67 | "fails when the bridge names only the old publisher"; walked in the container
- "It exits with 1 when a platform must be held" | web/tests/cli.test.ts:17 | "stops the job, and --fix repairs the feed on disk so that it passes"; the README command was run and gave 1
- "Tests run electron-updater 6.8.11 on the samples and on odd feeds, and its answers must match the desk's." | web/tests/oracle.test.ts:123 | four sample folders before and after the feed is corrected, and twelve edited feeds, each with the sample list; the four folders also with eight more kinds of copy
- "A Windows build is held if its own app-update.yml would refuse the next one." | web/tests/reach.test.ts:105 | "a build that does not name its own signer is held, even when all copies take it"
- "Opens a folder from disk and checks again when a build changes it" | desktop/src/main.ts:30 | the Electron shell was started on Linux, a folder opened and its files replaced: the panels went from 1.8.6 to 1.9.0
