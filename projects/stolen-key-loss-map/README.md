# stolen-key-loss-map

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://stolen-key-loss-map-demo.tanglement.dev

![main screen](docs/screenshot.png)

A small company issues digital tokens, each backed by a real bond, and a handful of keys control them. Its technical head wants to know what a thief could take with one stolen key before an alarm stops it, and whether today's changes made that worse. This demo reads a short description of the keys, tries every sequence of moves a thief has, and shows the largest loss with its steps. It then runs that theft against a small working system and measures the loss. The issuer, the names and all amounts are invented.

## Try it

1. Press **Show me the theft**. The operations key alone costs 1,485,000. You see each step with its hour, the rule that allowed it and the loss so far.
2. Press **Run it on the live system**. A thief process gets the real key file and does those steps over HTTP. After about 50 seconds **Computed loss** and **Measured loss** both read 1,485,000.
3. Press **Give the second signature to the treasury**. The headline now says that two keys are needed. Press **Run it on the live system** again: step 3 is refused, with the ledger's own answer.
4. Under **Changes from agents**, press **Check** on each of the five changes. Three are blocked, one needs a person, one passes. Open **JSON for the agent** to see what an agent would read.
5. Under **The log of the signing service**, press **Change one old line**. The check names the line. To see an alarm at work, press **The custodian goes silent**: after two missed statements the ledger stops new tokens.

## Why it is built this way

- **The model is tested against a running system.** A model can be wrong. In CI every attack found for one and two keys is run on the real services and must cost exactly the computed amount, and 3,000 random attacks may never do better.
- **The Terraform plan decides who holds a key.** The design can say that two people sign while both signatures come from one key. The plan shows that, and also who can reach a key through another role.
- **The gate has one rule.** No change may lower the number of keys a thief needs, or raise what one key can cost, without a person agreeing. Agents may change everything else. Any edit of the description file needs a person too.
- **No language model is asked.** This answer has to be the same every time.

## Technical details

- Rust workspace: `core` (search, plan and IAM reading, no input or output), `cli` (`lossmap`), `lab` (the services), `web` (axum). The page is React and TypeScript.
- Each visitor who runs an attack gets four processes: ledger, signer, custodian and watcher, with new ed25519 keys. The ledger stands in for a token contract, the signer for a cloud key service. One hour runs as one second. At most four systems run at once, for five minutes each.
- `lossmap check --base main` compares `lossmap.toml` and `plan.json` with the base. Exit code 0 passes, 1 needs a person, 2 is blocked. `examples/gate.yml` is a GitHub Actions workflow to start from; it has not been run against a cloud account.
- [docs/MODEL.md](docs/MODEL.md) has the moves, the argument for using full caps and six small systems worked out by hand. [docs/IAM.md](docs/IAM.md) has the AWS rules that are read and those that are not.
- The plans in `sample/` were made by Terraform, offline, from the files next to them. `sample/make-plans.py` makes them again.
- Tests cover the six hand-worked systems, the search against a plain one without shortcuts, the five changes, IAM rules, signatures, the log chain, oversized input, and a ledger broken on purpose, which the comparison must notice.
- The result holds within the description, up to 72 hours, for one and two keys (three on the command line). Not covered: faults in contract code, a dishonest custodian, cloud conditions the tool does not know (read as allowed and listed).
- Not included: a chain, wallets, sign-in, other clouds, alert channels.

```sh
docker build -t stolen-key-loss-map . && docker run -p 8080:8080 stolen-key-loss-map
```
