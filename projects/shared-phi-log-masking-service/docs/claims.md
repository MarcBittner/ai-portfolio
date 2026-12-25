# Claims

- "The page reads "Masked: 1 DOB, 3 MBI, 1 SSN"." | internal/server/static/app.js:36 | pressed Mask lines on the live page
- "The first two lines get the same token, because they hold one Medicare number written two ways." | internal/mask/mask.go:112 | live page showed the same MBI token on lines 1 and 2
- "The answer is Block: do not ship this, and the table shows line 3 with the Medicare number and birth date back in clear text." | internal/mask/review.go:50 | Review change on the live page with the preselected option
- "One set of patterns for every caller." | internal/mask/mask.go:36 | read the code; all four patterns are in this file
- "The Python filter withholds on failure." | src/phimask/__init__.py:38 | pytest, including the unreachable service test
- "A token is a keyed hash, cut to eight hex characters." | internal/mask/mask.go:113 | live page tokens have eight hex characters
- "Losing an identifier rule blocks the review." | internal/mask/review.go:55 | live page: Turn off MBI masking gave Block; SSN branch read in code and go test ./...
- "A Medicare number split by spaces, a Social Security number with no hyphens, and a date with no label all pass through." | internal/mask/mask.go:36 | posted each to /v1/mask on the live service; all came back unchanged
- "The service refuses a masking call of more than 200 lines, and reads at most 64 KB of JSON." | internal/server/server.go:18 | read the code

## Not run
- `git clone`: the commands after it were run from a sparse checkout.
- The command line check against a running service was not run; `tests/test_client.py` covers the client.

## Pictures
pending

## Unsure
none
