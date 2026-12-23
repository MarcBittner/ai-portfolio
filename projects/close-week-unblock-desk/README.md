# close-week-unblock-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://close-week-unblock-desk-demo.tanglement.dev

![close week desk screen](docs/screenshot.png)

An engineering manager on a bookkeeping product has five working days until bookkeepers close the month, and five engineers are each stuck on something. This desk ranks who to unblock first, shows what each fix costs in time and risk, and shows what still ships before the close. One of the bugs can be reproduced on a real database before choosing the fix. The team, firms and numbers are invented.

## Try it

1. Press **Reset sample data**. The header reads 5 working days left and 5 engineers stuck, and **Bank feed posts some transactions twice** is ranked first.
2. Press **Test: look before saving**. The same 12 transactions arrive twice at once, and 12 duplicates are saved.
3. Press **Test: unique key**. The same delivery saves 12 rows and no duplicates.
4. Choose **Unique key on bank transaction id, skip repeats**, type a reason in **Why this one?** and press **Decide and unblock**. The decision log keeps the reason and the test result, and the **Close plan** shows the fix and the work behind it shipping before the close.
5. Select **Accounting platform sync hits its rate limit**, choose **Keep waiting for the vendor**, give a reason and press **Decide and unblock**. The close plan marks that work as **slips**.

## Why it is built this way

- The queue ranks by firms affected and work waiting behind, per hour of the manager's time. The longest wait is not always the most costly one.
- The duplicate bug is run, not described. Looking before saving seems safe until two deliveries arrive together, and only a test with both at once shows it.
- A decision needs a written reason and is stored with its test result, so the team can see later why a shortcut was taken.
- The close plan books each blocker fix before the work behind it, so nothing is shown as done while its blocker is still open.

## Technical details

React with Redux Toolkit on the front, Node and Express on the back, TypeORM on PostgreSQL, TypeScript throughout in strict mode.

- `src/plan.ts` holds the ranking and the close plan as pure functions.
- `src/importTrial.ts` delivers one batch in two concurrent transactions. A short pause between lookup and write stands in for a slow provider, so the race shows every time. The unique key version uses an insert that ignores conflicts.
- The container carries its own PostgreSQL. Set `DATABASE_URL` to use another server. The schema is created by TypeORM on start.
- Tests cover the ranking, the close plan, the three guards under concurrent delivery, and the API's refusals.
- Not included: sign-in, migrations, a real bank feed, and separate sessions per visitor. Everyone shares one decision log, which **Reset sample data** clears.

Run it:

```sh
docker build -t close-week-unblock-desk . && docker run --rm -p 8080:8080 close-week-unblock-desk
```
