# Claims

- "The role comes from what the job called." | policy.go:35 | window 30 left out the snapshot call: 7 of 8 calls; window 90: 8 of 8
- "The replay covers the whole log." | main.go:84 | short window showed the snapshot call as denied
- "Deletion needs both proofs." | main.go:215 | Delete old key disabled before the break-in run and with the wildcard; TestNothingIsDeletedWithoutProof passed
- "The pipeline proves who it is with a signed token." | identity.go:59 | edited token: signature does not match; hour-old token: expired
- "A wide trust rule is caught." | main.go:110 | ticked the wildcard on Commission statements: three attempts got in, delete disabled
- "Replays the recorded calls and runs six break-in attempts" | main.go:110 | 6 of 6 break-in attempts listed

## Not run

- The live address: this session's network refuses the host. The Try it steps were run with a browser against the program built here.
- `docker build`: no container engine was used.

## Pictures

Pending, added by a script.

## Unsure

Nothing.
