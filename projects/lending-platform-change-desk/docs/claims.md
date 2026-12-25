# Claims

- "The replay and the review share the connection sum." | src/main/java/desk/PreviewReview.java:96 | review and replay both call ConnectionBudget.usable and safePoolSize; risky file said pool 4, replay said pool 4
- "Both keep 10 connections back and divide the rest among instances." | src/main/java/desk/ConnectionBudget.java:20 | replay with 100 max connections showed 90 free
- "The review reads the JSON from a Pulumi preview." | src/main/java/desk/Application.java:14 | ran the review command: risky file exit 1, fixed file exit 0; {"steps":[]} posted to the live code locally gave SAFE TO APPLY
- "Unchanged resources count toward connections." | src/main/java/desk/PreviewReview.java:77 | read the code: no op filter in connections()
- "The loan fix is in the data lookup." | src/main/java/desk/DeskController.java:52 | local: amara got 404 on LN-2001, joseph 200; no header gave 400
- "Keep **Signed in as** on Amara and **Loan number** on LN-2001, and press **Open loan**." | src/main/resources/static/index.html:1 | live walk: 200 before, 404 after
- "You see "Repayments are failing or waiting": 200 database connections wanted, 90 free, 880 repayments failing per second." | src/main/java/desk/ConnectionBudget.java:23 | live walk showed 200, 90 and 880
- "After the fix it is 404." | src/main/java/desk/DeskController.java:52 | live walk: After the fix 404 Not found
- "The fixed endpoint returns a loan only when its lender is the officer's, and answers 404 for another lender's loan." | src/main/java/desk/DeskController.java:52 | local: amara on LN-2001 gave 404

## Not run

- `bitbucket-pipelines.yml` and `pulumi preview`: no cloud account here. The Pulumi program was typechecked only.

## Pictures

- pending

## Unsure

- none
