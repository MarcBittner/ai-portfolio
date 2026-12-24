# Claims in the README and what backs them

- "Ours, theirs, both, none, or cannot say, with build times and confidence" | internal/triage/triage.go:390 | TestNoBlameWhenNotSlower and TestAnUnexplainedKeyChangeIsChargedToNoOne; the fifth answer appears when the logs explain less than half
- "The sample build went from 2m 30s to 14m 06s, and both sides share the blame." | internal/triage/triage.go:311 | TestTheGuidedPathShowsTheQuotedTimes; an independent replay in Python over the two downloaded sample logs gave 148 s and 845 s for the replay, and the logs' own start and end times give the rest
- "The line under the table falls to 7m 14s, then to 6m 29s." | web/src/view.ts:10 | TestTheGuidedPathShowsTheQuotedTimes; an independent replay in Python over the two downloaded sample logs: without the variable change the build is 411.5 s shorter
- "Together they save 7m 37s, not the 10m 47s you get by adding them up." | web/src/view.ts:18 | TestTheGuidedPathShowsTheQuotedTimes; read on screen after ticking both
- "Press "Use the 261 complete actions"." | internal/api/api.go:149 | TestCutOffUploadIsRefusedThenReadOnRequest; pressed in a browser at 1360 and 390 px
- "It can name nine causes: executor queue, lost cache results, slow workers, slow file transfer, changed environment variables, execution properties or flags, source edits and new actions." | internal/triage/words.go:12 | counted in the texts table; an invented log pair of 19,000 actions with all kinds mixed was analysed
- "The shares add up even when causes multiply." | internal/triage/triage.go:404 | TestSharesSplitTheInteractionAndAddUp, worked by hand, and TestFindsThePlantedCauses on the sample
- "Each cause gets its average effect over every order of switching them on (a Shapley split)." | internal/triage/triage.go:404 | TestSharesSplitTheInteractionAndAddUp: 23 s and 5 s by hand
- "It caps parallel executions at the highest number seen, and reruns the build with each cause on or off." | internal/triage/replay.go:154 | TestReplayKeepsTheJobLimit
- "Two reasons for one miss share it." | internal/triage/classify.go:238 | TestTwoReasonsForOneMissShareIt: 19.5 s each, 0 s saved by fixing one alone
- "A new cache key that the log does not explain is charged to no one." | internal/triage/words.go:103 | TestAnUnexplainedKeyChangeIsChargedToNoOne
- "With fewer than five such actions, or fewer than three on a host, it names no slow host." | internal/triage/triage.go:188 | TestNamesTheSlowWorker for the positive case; read in the code for the limits
- "16 MB and 20,000 actions per log, two analyses at a time." | internal/api/api.go:24 | TestBadUploads; three visitors at once each sent two 10 MB logs to a 256 MB container: all answered, 176 MB used
