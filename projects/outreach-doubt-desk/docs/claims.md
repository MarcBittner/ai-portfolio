# Claims in the README

- "A doubt is asked about only when it matters." | src/doubtdesk/rules.py:264 | tests/test_doubt.py: a similar account with no effect is not asked, a billing twin is, and so is a twin that would only change a number in the text
- "A late feed holds only the messages it could spoil." | src/doubtdesk/rules.py:145 | tests/test_doubt.py with each of the five feeds late
- "The approval is checked again at the send." | src/doubtdesk/actions.py:103 | tests/test_send.py: ticket, opt-out, deal and a changed usage number each stop it
- "Code reads the text before it may go." | src/doubtdesk/draft.py:60 | tests/test_text.py: sixteen false texts refused, all sample drafts pass
- "The page says who wrote the text." | src/doubtdesk/draft.py:164 | tests/test_text.py against a small HTTP gateway, a dead address and no address; web/src/view.test.ts for edited text
- "The plan renews in 39 days." | src/doubtdesk/rules.py:92 | by hand: 12 January to 20 February 2027 is 19 + 20 days
