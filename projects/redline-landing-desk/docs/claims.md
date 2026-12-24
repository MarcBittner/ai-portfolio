# Claims in the README and what was run

- "An assistant drafts eight changes." | lib/seed.ts:83 | tests/store.test.ts, the sample matter opens with eight redlines; the browser counted eight in the queue
- "That clause is now 7.2, and 6.2 is about confidentiality." | lib/seed.ts:68 | by hand: version 1 has Confidentiality as 5 and Liability as 6; version 2 puts one clause in before both, so 5 becomes 6 and 6.2 becomes 7.2; tests/store.test.ts checks the same
- "Landing is closed, because clause 9.2 would point to a deleted clause." | lib/engine/evaluate.ts:198 | by hand: 8.2 of version 1 cites 3.4 and is 9.2 after the new clause 5; walked in the container
- "The draft also cut the notice from 90 to 30 days, which nobody asked for." | lib/seed.ts:107 | by hand: the instruction names no figure; walked in the container
- "It shows the changes since version 1 as tracked changes." | lib/docx.ts:10 | tests/docx.test.ts accepts and rejects them all; the downloaded file was opened in LibreOffice, which showed them as tracked changes
- "Clause text stores the id of each clause it cites." | lib/engine/refs.ts:23 | tests/engine.test.ts, cross-references
- "Edits to different words of one sentence merge, but a person must confirm the sentence." | lib/engine/evaluate.ts:178 | tests/engine.test.ts, two people changed the contract
- "The limit: edits to different sentences merge without a question." | lib/engine/evaluate.ts:176 | a limit, read in the code: only sentences changed on both sides are asked about
- "Words that are missing, occur twice, or sit inside a longer number are refused." | lib/engine/prepare.ts:27 | tried "30 days" in "130 days": it was accepted before this review and gave "160 days"; now refused, tests/engine.test.ts
- "A new figure, a capitalised term nobody defined, or a "shall", "may" or "not" that came or went needs a decision." | lib/engine/evaluate.ts:35 | tests/engine.test.ts, what the drafter got wrong; tried dropping a figure beside one that was asked for: it passed before this review, now named
- "The limit: other changes of meaning are only marked in the text." | lib/engine/evaluate.ts:35 | a limit: swapping "reasonable" for "good" raises no question
- "Rules draft plain instructions such as `Change 45 days to 60 days in clause 4.2`, and the page says so." | lib/draft.ts:104 | run in the container with no address, a dead address, a gateway that hangs and one that answers nonsense: rules drafted it each time
- "A stale landing gets a 409 with fresh checks." | lib/store.ts:133 | tests/store.test.ts, landing is refused; two tabs in the browser
- "So does the next new visitor once it was idle for 6 hours." | lib/store.ts:25 | read in the code; not waited for
- "It has 25 seconds and one chance to repair a failed draft." | lib/draft.ts:72 | a gateway that hangs: rules answered after 25.4 seconds; tests/draft.test.ts, sent back once
- "hand-worked cases, 3000 random merges, eight redlines worked through to version 12, landings at the same moment, and a 520-clause contract." | tests/scale.test.ts:11 | npm test; by hand: 40 parts with 12 clauses each and 40 headings make 520; version 4 and eight landings make 12
