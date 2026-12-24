# Claims in the README and what was run

- "The page says **Not yet**: 6 of 48 requests get a different answer from the new service." | tests/SliceCutover.Tests/SliceTests.cs:316 | test; all 24 students recomputed in a separate Python script: 6 differ, $4.15 in total
- "All 48 now agree, and the page says **Ready to switch**." | tests/SliceCutover.Tests/SliceTests.cs:52 | test; pressed in the browser at 1360 and 390 px
- "DB2 does not hear of it, so the payment run would now pay $1,600.00 too much." | tests/SliceCutover.Tests/SliceTests.cs:114 | test; by hand: S00020410 has 12 credits of $3,200.00 a year, half is $1,600.00, withdrawn is $0.00
- "The switch needs 40 compared requests and 3 of every kind." | src/SliceCutover.Api/Domain/Gate.cs:9 | An_ordinary_week_is_enough_traffic_but_not_the_right_traffic: 42 requests, no withdrawal, refused
- "Replay **Ordinary week** and it fails, because no withdrawal was seen." | tests/SliceCutover.Tests/SliceTests.cs:73 | test; pressed in the browser
- "**A stopped relay does not lose a change.** The row and its outbound change are saved in one transaction." | src/SliceCutover.Api/Storage/RowStore.cs:67 | A_new_process_over_the_same_files_finishes_the_delivery at three stop points; container restarted with a change waiting, it arrived
- "That finds the old job's direct change to DB2, and a person chooses which value to keep." | tests/SliceCutover.Tests/SliceTests.cs:215 | test with both choices; both buttons pressed
- "A change that DB2 cannot hold is parked, and other students' changes continue." | tests/SliceCutover.Tests/SliceTests.cs:186 | test; 7.5 credits saved in the browser
- "Accepting a different amount needs the policy role." | tests/SliceCutover.Tests/ApiTests.cs:46 | test: the release role gets 403
- "Switching needs the release role, and a college certifies its own students only." | src/SliceCutover.Api/Program.cs:49 | A_campus_certifies_its_own_students_only; another college chosen in the browser, refused
- "`Access.cs` issues 15-minute tokens for any role, in place of an OpenID Connect provider." | src/SliceCutover.Api/Access.cs:45 | three roles exist, a token was asked for each; an unknown role gets 422
- "A new disk, or 30 minutes without a press, brings the sample back." | src/SliceCutover.Api/Domain/Slice.cs:28 | A_sample_left_half_way_is_put_back_for_the_next_visitor: kept at 29 minutes, put back at 31
- "pasted rows are checked in memory and never stored." | src/SliceCutover.Api/Domain/ExtractCheck.cs:12 | read the code: the check has no store and writes no log
- "Own rows: 2,000 per side and 1 MB per request." | src/SliceCutover.Api/Domain/ExtractCheck.cs:10 | 2,000 rows per side accepted, 1.1 MB answered with 413
