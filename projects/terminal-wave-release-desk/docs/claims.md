# Claims in the README and what backs them

- "The warehouse reports 385 terminals ready, and 264 are proven." | web/src/domain/advice.test.ts:19 | vitest; the proven units by hand: 121 C20 + 100 P60 + 43 U10
- "Golf North is now held, and the cost of delay rises from $27,400 to $36,500." | web/src/domain/advice.test.ts:41 | vitest, and pressed in the browser; by hand: 9,600 + 5,500 + 3,600 + 17,800
- "Two fixes for $600 bring the cost of delay down to $9,600, and Summer camps ships on time." | web/src/domain/advice.test.ts:32 | vitest, and pressed in the browser; by hand: 31 x $4 + 34 x $14 = $600, 4 weeks x $1,500 + 4 weeks x $900 = $9,600
- "A stolen terminal took a payment more than three weeks after the theft." | web/src/domain/sample.ts:60 | read on the page: stolen Dec 16, last sale Jan 9, 24 days
- "Paste, upload or edit any of the six CSV files" | web/src/domain/load.ts:9 | all six kinds are in the file list; warehouse and waves files were uploaded in the browser
- "Each week shows what blocks it, or what shipping then would cost" | web/src/Plan.tsx:101 | every week button was pressed in the browser
- "Each reported line ends in exactly one place: proven, being fixed, or blocked with a cause." | web/src/domain/reconcile.ts:232 | 150 runs with damaged files: reported less proven less fixing was always the sum of the causes
- "A swap reserve is kept for each model, and the plan does not give it to a wave." | web/src/domain/plan.ts:70 | vitest: 40 units ship from 50 with 10 kept, 41 do not
- "It is sized to last in 95 of 100 resupply periods, if swaps arrive at random (Poisson) at the weekly rate you enter." | web/src/domain/plan.ts:33 | vitest against Poisson(2) worked out by hand
- "A search compares the possible weeks of all waves." | web/src/domain/plan.ts:94 | vitest: equal to brute force on 60 random cases of three waves
- "With many similar waves the search can stop early, and the page then says so." | web/src/App.tsx:88 | vitest: a set of ten waves stops early and is marked
- "An unknown register state, a damaged serial or a serial listed twice is held until somebody settles it." | web/src/domain/reconcile.ts:278 | vitest; a serial that is also listed as scrapped stays held even after a bin count
- "The app cannot see a mistake that all three records share." | web/src/domain/reconcile.ts:251 | the rules only compare the files with each other and with the standards
- "Where stock, staging, software or merchants rule a week out, there is no button to force it." | web/src/domain/plan.ts:225 | vitest: no override is offered where no plan can work
