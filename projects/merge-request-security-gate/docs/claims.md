# Claims

- "Code checks the model's explanation." | app/services/explainer.rb:24 | live: answer named the file, labelled "Written by a model, checked by code"; bin/rails test 10 runs passed
- "It must stay within 700 characters and avoid listed phrases that play the finding down or propose a fix." | app/services/explainer.rb:24 | read check()
- "A finding already on `main` does not block." | app/models/finding.rb:8 | live: rexml listed under already on main, !41 mergeable after the fix
- "An approval belongs to a commit." | app/models/merge_request.rb:8 | test "a new commit resets approvals and refuses the old commit" passed
- "The server checks the rules when you merge." | app/services/gate.rb:92 | live: merge refused naming three rules
- "Six jobs in three stages" | app/services/sample.rb:3 | live pipeline panel showed build, test and security

## Not run

- Docker image.

## Pictures

- pending

## Unsure

- none
