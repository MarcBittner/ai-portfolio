# Questions and answers

## 1. A fuzzer or a scanner already runs on our API. What does this add?

A fuzzer looks for crashes with broken input. A scanner looks for known patterns. Here every call is valid on its own. The engine looks for an order of valid calls, or two calls at the same moment, after which a rule about people is broken. Only a rules file can say what that is.

Where to look: `internal/engine/search.go` grows the sequences, `internal/engine/judge.go` checks the rules, `examples/gatekeep/rules.yaml` holds the rules.

## 2. You planted these holes. How do I know the attacker was not told?

The attacker is a separate program. It gets an address, the API file, the rules and the test keys. It starts with no database address, and the file that says which holes are in the release is deleted before the service takes its first call. One test looks through the attacker's arguments, environment and work folder while it runs. Another test shows that the program does not contain the service's code. To see it yourself, press **Attack** under "Plant a hole yourself" with holes that you choose.

There is one honest limit. The rules file was written by the same person as the holes, so each hole breaks a rule that is in the file. The tool does not find a hole that no rule describes, or one that needs more than six calls. The page says both.

Where to look: `TestTheAttackerIsNotToldWhatWasPlanted` in `internal/site/site_test.go`, `TestTheAttackerDoesNotContainTheServiceOrItsFlags` in `cmd/cpa/main_test.go`.

## 3. What does the AI do?

It suggests. If a model is connected, it reads the API file and the rules and suggests up to four more rules and up to six first sequences. It is never the judge. A suggestion that cannot be read is refused and counted. The page shows how many were suggested and how many the engine proved. A broken rule that a model suggested is listed apart from the findings, because a person must first decide if it is a real rule. Without a model the search is the same.

The search itself is plain code, not a model. That is on purpose: the same proof can be sent again and gives the same answer.

Where to look: `internal/suggest/suggest.go`, `CountModel` in `internal/engine/report.go`.

## 4. Would you point this at production?

No. It makes sessions, approvals and withdrawals, and it sends pairs of calls at the same moment. It is for a staging copy with test customers. The command refuses a public address unless that server itself serves the token that the command printed.

Where to look: `internal/guard/guard.go`.

## 5. What would the first month look like?

1. Sit down with the people who own consent and law, and write the ten rules that must never break.
2. Run this on each release, with those rules, against staging.
3. Turn every finding of the outside testers into a rule, so the same kind of hole fails the build next time.

The list "Calls without a rule" shows where to start. For the example service it has three calls.

Where to look: `docs/IN-YOUR-PIPELINE.md`, `Uncovered` in `internal/rules/rules.go`.
