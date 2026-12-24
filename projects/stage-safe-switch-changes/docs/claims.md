# What backs the README

- "The verdict is red: line 3 takes down 8 services and cuts you off, so the last 4 lines never arrive." | web/src/core/words.test.ts:14 | npm test; counted by hand: preview (VLAN 31), podcast (30), front door and lobby camera (40), reception internet, file server, label printer and staff Wi-Fi (10) cross the office trunk; lines 5 to 8 follow the cut
- "The verdict turns amber: wait until 13:30, because the gap at 12:30 is only 10 of the 20 minutes needed." | web/src/core/change.test.ts:95 | npm test; by hand: 12:30 to 12:40 is 10, and 5 + 5 + 10 = 20 fits between 13:30 and 14:00
- "Line 3 looks harmless, but stage audio and video stop 4 min 20 s after you paste it." | web/src/core/change.test.ts:123 | npm test; by hand: 2 x 125 s queries + 10 s to answer = 260 s
- "The app then looks for a gap clear of shoots that run through that switch, and allows 10 minutes for it to boot." | web/src/core/change.test.ts:105 | npm test: at 15:00 the corrected guest Wi-Fi change waits until 18:00, because core-sw1 may restart
- "**It does not guess at unknown commands.**" | web/src/core/change.test.ts:226 | npm test, and typed an unknown command and a port with channel-group in the page
- "**Time needed:** 5 minutes to paste, 5 to watch when audio or video is touched (otherwise 2), and 5 to undo or 10 for a restart." | web/src/core/change.ts:218 | npm test; assumptions set as constants, not measured
- "**The 4 min 20 s** is the default IGMP membership timeout of 260 seconds." | web/src/core/net.ts:5 | by hand: 2 x 125 + 10
- "**Tests:** cases worked out by hand for each rule, plus 250 random command mixes that must undo exactly." | web/src/core/fuzz.test.ts:24 | npm test
- "up to 400 lines at once" | web/src/ChangeDesk.tsx:17 | pasted 501 lines in the page: it asks for at most 400
