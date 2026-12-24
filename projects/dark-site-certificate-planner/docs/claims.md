# Where the README's claims are checked

- "RIDGE goes dark on Feb 9, 2027, though its own certificates run until September." | tests/test_api.py:20 | pytest, the day, the reason and the end of its certificates
- "A test puts the same questions to OpenSSL and expects the same answers." | tests/test_trust.py:36 | pytest with the OpenSSL command line, on the days around every end date
- "The hub trusts the new CA first, then each site gets the trust and its certificate in one visit, and the hub's own certificate comes last." | tests/test_work.py:60 | pytest, the order of the steps in the plan
- "That is one day after its latest safe day, and RIDGE goes dark for two days." | tests/test_api.py:36 | pytest, February 3 is safe, February 4 makes two dark days
- "7 trips become 1." | tests/test_api.py:57 | pytest, trips for each choice
- "A private key is refused." | tests/test_trust.py:80 | pytest, the answer names the gateway
- "Nothing is done, renewal by end date, and the plan, day by day for each site" | tests/test_work.py:42 | pytest, the dark days of each site for each of the three
- "For each day it checks the path to a trusted CA, the dates of every certificate on it, and the CRLs, in both directions and for both tunnels." | src/darksite/trust.py:32 | pytest, tests/test_trust.py, each end date and an unknown CA; a day on which nothing begins or ends is taken like the day before
- "The app plays the work orders one after the other and refuses those that cannot be done any more." | tests/test_work.py:120 | pytest, a job at a site that is cut off is blocked
- "The plan sets up its own new CA and does not go on with a change that is half done." | tests/test_edges.py:103 | pytest, a CA name in use is passed over
- "A site that is dark at any moment of a day is dark on that day, so work on the day a certificate ends is too late." | tests/test_edges.py:46 | pytest, FLINT-2 on June 14 and June 15
- "found by moving one work order later while the others stay." | tests/test_edges.py:63 | pytest, each work order of the sample moved day by day until it does harm
- "20 sites with two gateways each, 365 days, 600 KB of input." | src/darksite/network.py:50 | read, and a run with 20 sites and 365 days inside 128 MB
- "Latest safe days are worked out for up to 40 work orders." | src/darksite/report.py:12 | read
