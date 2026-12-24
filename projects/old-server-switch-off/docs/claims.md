# Where the README's claims are checked

- "Office PCs keep the old DNS server until their lease ends, up to 8 days." | tests/test_judge.py | `test_a_changed_setting_still_holds_the_server_until_the_last_lease_ends`; by hand 11 January plus 8 days is 19 January
- "A search for the name DC01 finds 9 of 29 uses." | tests/test_judge.py | `test_a_search_for_the_name_misses_most_uses`; roles are not uses, so they are left out
- "If a newer export still shows the old server, the mark does not count." | tests/test_judge.py | `test_a_later_file_that_still_says_the_old_server_beats_the_mark`
- "the server leaves out any that remain." | tests/test_judge.py | `test_secrets_never_leave_the_readers`; the browser side is tested in web/src/App.test.tsx
- "Names from files are quoted for PowerShell, so they cannot end the string." | tests/test_judge.py | `test_a_name_from_a_file_cannot_end_a_powershell_string`
- "**A missing file is never a yes.** The answer is "not known" until every needed export is there." | tests/test_judge.py | `test_a_missing_file_is_never_a_yes`, `test_a_failed_later_file_is_a_gap_and_does_not_clear_anything`
