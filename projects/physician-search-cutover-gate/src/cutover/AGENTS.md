# Rules for changing physician search

For coding agents and for the people reviewing them. Each rule has a check in `gate.py`; a test fails if the two lists differ.

## R1 Never show a physician who asked not to be contacted
`opt_out_flag` is the old switch. `do_not_contact_on` is the newer date. Both apply, on or after that date.

## R2 No SQL text built from caller input
Pass values as parameters. Do not concatenate a parameter into a statement that is executed.

## R3 Return the same physicians as the old page unless R1 explains the difference
A physician who disappears or appears for any other reason is a defect. Differences R1 explains need an engineer's sign-off.
