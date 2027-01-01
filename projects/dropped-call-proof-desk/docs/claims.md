# Claims in the README

- "All calls, offices and phone numbers are invented." | src/callproof/simulate.py:48 | every address is from a documentation range, every number is 555-01xx or 555-09xx
- "The rules see the files and not the simulator." | src/callproof/diagnose.py:67 | diagnose.py imports nothing from simulate.py or settings.py; downloaded evidence loaded back gives the same verdict (tests/test_api.py)
- "One test takes evidence away in 144 combinations, and no verdict names a wrong owner." | tests/test_desk.py:101 | 6 tickets x (32 - 8 sets without a capture) = 144
- "A capture filtered to SIP is not taken as silence." | tests/test_desk.py:149 | SIP-only copies of the sample captures, each side in turn: no verdict names a wrong owner
- "Two clocks become one time line." | src/callproof/capture.py:90 | a hand-made pair with a 3.42 s skew is recovered to 0.1 ms (tests/test_diagnose.py)
- "A repair must also hold at peak." | src/callproof/settings.py:58 | flood limit 5000 fixes the ticket and is held at 220 calls, and passes at 100 calls
- "is fixed, yet the desk says "Do not make this change yet": at 220 calls the limit would drop 55% of the audio." | tests/test_desk.py:59 | 220 x 50 = 11,000; 5,000 pass; 6,000 of 11,000 = 55%
- "uploaded files are read in memory for one request and are not stored." | src/callproof/main.py:34 | container run read-only; a 2 MB upload does not roll over to disk in tests/test_api.py

The sample captures were also read with tshark: 106 of 1,697 packets lost at the SBC (6.2%), the figure the desk shows.
