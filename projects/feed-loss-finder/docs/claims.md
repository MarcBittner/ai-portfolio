# Claims in the README

- "In the tests the app names the same cause for more than 99.7% of the packets in each of six recordings." | web/src/engine/samples.test.ts:38 | `npm test`: all six recordings pass the limit 0.997 against lab/truth
- "1,563 of 1,875 packets are lost." | web/src/ui/ui.test.ts:24 | opened the first sample; the lab log lists 1,563 packets dropped for size; 1,875 video packets are in the camera-side file
- "The size fault is gone, and the next one shows: the feed needs 1,475 kbit/s, the link carries 998." | web/src/engine/diagnose.ts:203 | read on the page after step 3; the lab link was set to 1,000 kbit/s
- "The advice moves from resends to parity, because resends need 2.4 seconds." | web/src/engine/samples.test.ts:79 | typed 1000 in the field: the advice changed; 4 round trips of 603 ms are 2,412 ms, rounded up to 2,420
- "The chart shows that packets over 1,340 bytes never arrive." | web/src/engine/samples.test.ts:43 | the lab link was set to 1,340 bytes
- "All 350 frames are shown." | web/src/engine/samples.test.ts:64 | read on the page in round 3; 14 seconds at 25 frames a second are 350
- "It found 998 kbit/s and 40 kB." | web/src/engine/samples.test.ts:46 | `npm test`: rate within 1%, buffer within 5% of the lab's 1,000 kbit/s and 40,000 bytes
- "The predicted load was within 5%." | web/src/engine/samples.test.ts:62 | `npm test`: rounds 2 and 3 of the first sample
- "So address translation and wrong clocks do not matter: the lab's second clock is 2.4 seconds off." | lab/record.py:159 | the far-side files carry other source addresses and a shifted clock; pairing passes in all tests
