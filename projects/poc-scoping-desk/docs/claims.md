# Claims, for the reviewer

Everything was run on a local copy with Python 3.11, because this session's network blocks the live address. "Browser" means Chromium against that local copy.

- ""Too slow" and "not sure yet" are different answers." | src/pocdesk/tradestudy.py:6 | Radar sample: 38 ms against 8 is out at 4.8 times. Factory sample: the CPU design at 38 ms against 40 stays in.
- "A design that misses the time or power limit by up to 50% is marked for a spike." | src/pocdesk/tradestudy.py:29 | Moved the radar limit: the 6 ms GPU design is a spike at limits of 5 ms and 4 ms, and out at 3.9 ms.
- "Limit: cost and schedule do not rule a design out." | src/pocdesk/tradestudy.py:37 | Radar sample: the FPGA design is over on cost and on weeks, verdict spike, and it is recommended.
- "The page shows how easily the answer changes." | src/pocdesk/tradestudy.py:75 | Browser: with the schedule slider at 8 the page lists three moves that bring the FPGA design back.
- "Limit: it moves one weight at a time and leaves the estimates alone." | src/pocdesk/tradestudy.py:77 | Read: one criterion per pass, kept between 1 and 8. The rows with estimates are reused.
- "The success criteria carry the customer's own limits." | src/pocdesk/plan.py:19 | Browser: 8 ms, 30 W and the standard appear in the criteria. test_plan_success_criteria_carry_the_customer_limits passes.
- "Limit: unit cost and the deadline do not become criteria." | src/pocdesk/plan.py:20 | Read the five criteria of the radar sample: neither $6k nor 10 weeks is there.
- "A missing fact becomes a question." | src/pocdesk/discovery.py:49 | Browser: six questions for the thin sample, two for the factory sample.
- "In the factory sample "a 15 W budget" is missed and asked for again. A note that says "not air-gapped" is read as air-gapped." | src/pocdesk/discovery.py:31 | Factory sample: power not stated, and the power question is listed. Parsed "The plant is not air-gapped": air_gapped is true.
- "The ground server needs a network, and the plain processor takes 4.8 times the time allowed." | src/pocdesk/tradestudy.py:30 | Browser: "Estimated latency 38 is 4.8x the 8 limit."
- "The recommendation moves from the FPGA design to the GPU design." | src/pocdesk/tradestudy.py:55 | Browser with the slider at 8.
- "Known gap: with a window of three weeks or less, one row of the weekly plan shows a range that runs backwards." | src/pocdesk/plan.py:36 | Built plans for 3 and 2 weeks: "Weeks 3-2" and "Weeks 3-1".

## Not run

- The Try it steps on the live address: this session's network refuses it. The same steps were done in a browser on the local copy, and the results in the README come from there.

## Pictures

- `docs/main.webp`: pending. Screen to take: the radar sample, from the limits to the trade study table.
- `docs/after.webp`: pending. Screen to take: the radar sample with Time to proof of concept at 8, sliders and table in view.

## Unsure

- None.
