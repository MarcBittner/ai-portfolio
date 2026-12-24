# consent-path-attacker

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://consent-path-attacker-demo.tanglement.dev

![main screen](docs/screenshot.png)

Some companies tell games how old a player is and ask a parent before a child may chat. Their worst bug is not a crash. It is a normal call, made in the wrong order or by the wrong person, after which a young child has open chat and the log says a parent agreed. This demo looks for such an order. It sends thousands of short sequences to a running consent service as a child, a parent, two games and a stranger, and checks after each one that no rule is broken. When a rule breaks, it shows the shortest way to do it and tests the fix. The service, the games and the children are invented.

## Try it

1. Press **Attack release 2.7**. Within seconds a card says "Open chat is on for Child B. The only yes was for Child A." Below it are the four calls that did it. Press **Run it again, step by step** to send them live. The event list of Child B shows no yes.
2. Open the card "One code for Child A was accepted 2 times." It shows how often the rule broke in 200 pairs. Press **Check the code twice**. After about half a minute the page says "This fix does not hold." Press **Lock the row**. The page says "This fix held in this budget."
3. Under "Plant a hole yourself", tick any hole and press **Attack**. The attacker is not told which one. The result shows how long it took to find it.
4. Press **Attack release 2.6**. After about a minute the result says "Nothing found in this budget". The list "Not covered" comes first.
5. Under "Your own API", paste an OpenAPI 3 file and press **Show the plan**. You see which call feeds which, the calls without a rule, and a rules file to start from.

The **3-minute tour** button walks the first four steps. You can leave it at any point. At most two runs go on at a time. If both places are taken, the page shows your place in the line.

## Why it is built this way

- **The judge is not the attacker.** After each sequence the rules are checked against the service's own event list and a fresh read by the customer's server. What the attacker expected does not count. A broken rule becomes a finding only after it was cut to its shortest form and broke again three times on new sessions.
- **The search follows the data.** It reads from the OpenAPI file which answer gives a value to which later call, and it only uses values it has seen. A sequence that leads to a state already seen is dropped. The same budget is also spent on a plain random order, and the page shows what that found.
- **A fix is tested, not believed.** The fixes are written by hand. The run sends the old proof again, repeats the whole search, and checks that a parent can still say yes. One offered fix is wrong on purpose, and the run shows it.
- **Races are real and counted.** Two calls are sent at the same moment 200 times. The service has no sleep to help. In its transactions it writes a chained audit row between reading and changing a record, on the fixed branches too. That is real work, and it makes the time in which a race can happen longer. The rate on the page is therefore higher than in a service without that row.

## Technical details

**Stack.** Go for the service, the attack engine, the command and the web server. PostgreSQL for the service. Next.js with TypeScript for the page, exported to static files.

**How it is put together.** `cmd/gatekeep` is the invented service with 14 calls and eight holes that a flag file turns on. `cmd/cpa` is the attacker, a command that also works on your own test copy. `cmd/site` serves the page. For each run it starts a new service and a new attacker as separate processes, with a database schema of their own, and removes them after the run or after 90 seconds.

```sh
go build -o cpa ./cmd/cpa
./cpa run --openapi api.yaml --rules rules.yaml --actors actors.yaml --target http://localhost:9000 --budget 60s
```

The command ends with exit code 1 when a rule is broken, and it writes a JSON evidence file, a Go test and a curl script. It refuses a public address unless that server allows it. See [docs/IN-YOUR-PIPELINE.md](docs/IN-YOUR-PIPELINE.md), [docs/RULES.md](docs/RULES.md) and [docs/QUESTIONS.md](docs/QUESTIONS.md).

**What the tests cover.** Each of the eight holes is found within a fixed number of calls, and no call can be removed from its proof. The release without holes has no finding with ten times that number. The wrong fix is caught, and the right one survives 5,000 pairs. The generated Go test fails on the broken release and passes on the fixed one. Public targets, names that change their address, and redirects are refused. Files that are too large, loop, or use many aliases are refused fast. Two visitors run side by side, the third waits, and no process is left behind.

**What is not included.** It finds only holes that a rule describes and that need at most six calls. It does not say that a release is secure. The judge trusts the event list of the service. A model can suggest rules and first sequences if `LLM_GATEWAY_URL` is set. Without it the search works the same. There is no sign-in, and nothing a visitor pastes is kept.

**Run it.**

```sh
docker build -t consent-path-attacker . && docker run --rm -p 8080:8080 consent-path-attacker
```
