# What backs the README

- "A retry cannot post twice." | src/StatementDesk/HeadOffice.cs:49 | tests A_lost_reply_is_resumed_without_a_second_invoice, Twenty_visitors_posting_at_once_post_once, The_ledger_refuses_the_same_key_with_other_amounts
- "Two people cannot fix the same thing twice." | src/StatementDesk/Desk.cs:129 | test The_second_visitor_on_the_same_cause_is_told_and_a_stale_view_is_refused sends the same fix twice at once: one 200, one 409
- "Every fix is also compared with the receipt journal, card settlement, drawer count, register sale count and closing stock scan." | src/StatementDesk/Diagnosis.cs:310 | test Every_cause_has_exactly_one_accepted_fix_and_the_order_does_not_matter; Judge runs for each fix that is shown or applied
- "In the sample, five rounding failures become one store setting, and no sale is edited." | src/StatementDesk/Sample.cs:161 | GET /api/causes/cash-rounding-tor lists 5 sales; after the fix the change log says no sale edited
- "The top line says 7 of 10 store statements cannot post." | tests/StatementDesk.Tests/DeskTests.cs:13 | test The_day_has_seven_held_statements_and_seven_causes
- "Four fixes pass validation." | src/StatementDesk/Sample.cs:192 | GET /api/causes/serial-mismatch-seo-1-1164-sr-20418: 4 fixes, validationPasses true on each, accepted true on one
- "There is still one invoice voucher, and the store receivable is 0.00." | tests/StatementDesk.Tests/DeskTests.cs:91 | test A_lost_reply_is_resumed_without_a_second_invoice, and the browser walk on MIA-1114
- "Posting steps, vouchers at head office, and sales compared with five independent sources" | src/StatementDesk/View.cs:6 | the statement screen lists five rows
- "The sample day has seven causes: a lost card payment, sales sent twice, sales still on a register, an item not released to a company, missing cash rounding, a wrong serial, and a POS extension that charges engraving without writing the line." | tests/StatementDesk.Tests/DeskTests.cs:13 | test The_day_has_seven_held_statements_and_seven_causes
- "An export can hold 500 sales and 1 MB." | src/StatementDesk/Check.cs:10 | test Oversized_exports_are_refused_in_words, and 501 sales sent to /api/check: 422, At most 500 transactions
- "All visitors see the same day." | src/StatementDesk/Program.cs:14 | browser walk: a fix sent by a second client closes the cause on the page that is open
- "Ten stores in seven currencies, with tax inside or on top of the price, built from a fixed seed." | src/StatementDesk/Sample.cs:40 | counted in StoreList: 10 stores; USD, EUR, JPY, KRW, SGD, CAD, CHF
