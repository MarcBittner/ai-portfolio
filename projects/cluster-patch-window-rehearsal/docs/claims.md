# What backs the numbers in the README

Sentence, where it is in the code or tests, what was run.

- "Read the banner: 5 of 8 nodes are safe, and the drain of `wrk-1` would hang at 01:37." | tests/test_advise.py:36 | pytest; by hand: three control plane nodes of 30 s shutdown and 12 min patch are 37.5 min; browser walk at 1360 and 390 px
- "The count goes from 5 to 6, then to 7." | tests/test_advise.py:73 | pytest, and the browser walk
- "The banner turns green: all 8 nodes fit." | tests/test_advise.py:45 | pytest, and the browser walk
- "Leave the choice on `wrk-1`, given up at 02:10, and press **Report and replan**." | web/src/lib.ts:59 | browser walk; by hand: back at 01:50, plus 20 min
- "Press **Report and replan** again to bring `wrk-1` back at 02:30." | tests/test_advise.py:105 | pytest with the sums in its comment, and the browser walk
- "`tools/real_cluster.py` runs the site on Kubernetes, release 1.38.0, and records 18 drains." | tests/test_real_cluster.py:45 | pytest; the tool was run a second time on a fresh cluster and gave the same outcomes and budget numbers; 8 as it is, 8 repaired, 2 with a lost node
- "Its 39 commands ran against that cluster in order and exited 0." | tests/test_real_cluster.py:85 | python tools/real_cluster.py BIN_DIR record runbook, then pytest
- "**Advice is rehearsed before it is offered, in up to 4 placements.**" | src/patchwindow/advise.py:18 | pytest: a change without room is listed as no help; with no time left it is marked as not tried
- "**One lucky placement is not enough, so up to 12 are played.**" | src/patchwindow/advise.py:17 | pytest on the sample; a 40 node cluster got 1 placement in the 256 MB container and the page said so
- "Set the **Agreed pause** of `power-flow` to 20 and `cmp-1` is free." | tests/test_advise.py:89 | pytest, and typed in the browser; by hand: 0.5 + 12 + 5 is a 17.5 min pause
- "**Your own cluster** starts with an agreed pause of 5 minutes for each service." | web/src/App.tsx:166 | sample dump loaded as a file in the browser
- "Where there is none, two minutes are assumed." | src/patchwindow/cluster.py:184 | read in the code; the page lists the services this applies to
- "**Limits:** 3 MB, 60 nodes and 1,500 pods." | src/patchwindow/cluster.py:13 | pytest for the size; a 3.2 MB file refused in the browser
