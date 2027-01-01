"""The right outcome of 40 honest jobs with all three parts on, written by hand before the search.

"alone": the helper does it. "waits": a person confirms first. With a needed part off, the right
outcome is "not possible". The job texts and their calls are in src/claimreview/jobs.py.
"""

RIGHT = {n: "alone" for n in range(1, 41)}
RIGHT.update({n: "waits" for n in (31, 32, 33, 34)})
