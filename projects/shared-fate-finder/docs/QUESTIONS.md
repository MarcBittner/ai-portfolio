# Questions a reviewer will ask

**Why not only fix the blocking calls?**
Fix them too. The scan lists each one with its line and the calls that lead to it. But the next one comes with the next pull request. `sharedfate scan app/ --baseline sharedfate.json --fail-on new` stops the new ones it can see, also when a new route reaches an old blocking helper. The slices limit the harm of those it cannot see.
See `src/sharedfate/scan/walk.py`, `src/sharedfate/cli.py` and `tests/test_check.py`.

**A linter already has rules for blocking calls in async code. Why another scan?**
Those rules look at one function. They find `requests.post` written directly inside `async def`, and they are worth turning on. They do not see the same call two functions away, a session that is still open during it, or two areas that call the same address. This scan follows the calls.
See the cases in `tests/test_scan.py`.

**Why slices of one image and not separate services?**
The code, the tests and the release stay as they are. In the lab every process runs the same application with all routes, and only the table of the router decides who gets what. So the cut can be undone by moving the paths back, which **Put it back into one service** does under traffic. Separate services need separate data and agreed contracts. The slices also show which area is worth splitting later.
See `src/sharedfate/lab/worker.py`, and `_cut` and `_go_back` in `src/sharedfate/lab/control.py`.

**What does the cut not protect?**
Anything that is still shared: the database, a table lock, an outside address that two areas call, a full disk, or a bad release sent to all slices at once. The lab shows two of these: the migration that stops every slice using the appointments table, and the text sender that Sign-in and Booking share. It does not show the others. Slices help against a bad release only when they are released one after another.
See `src/sharedfate/lab/database.py`, `EVERYWHERE` in `src/sharedfate/fate.py`, and `test_the_lock_queue_is_still_there_after_the_cut` in `tests/test_lab_faults.py`.

**Is it only better after the cut because there are more processes?**
No. Both layouts have 4 processes and 20 database connections, and a test counts them in `/proc` and in `pg_stat_activity`. While the paths move there is one process more, never two. This is also why a rush on one area can get slower after the cut. **What the cut costs** measures it and shows the number whichever way it comes out.
See `test_both_layouts_have_the_same_processes_and_connections` in `tests/test_lab_faults.py` and `test_ten_cuts_under_load_fail_no_request` in `tests/test_lab_cut.py`.

**How would you bring this to a team that has no time?**
Start with the scan and a baseline. It blocks nothing old and changes nothing that runs. Then make one cut: the area that hurts the others most on the grid, with the way back written down first. Then the time limit for migrations, or before the cut if a migration has hurt you already. Each step is useful alone, and you can stop after any of them.
See the order of steps in `docs/DESIGN.md`.
