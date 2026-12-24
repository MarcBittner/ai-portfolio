# bounty-bug-sibling-hunt

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://bounty-bug-sibling-hunt-demo.tanglement.dev

![main screen](docs/screenshot.png)

A researcher reports a bug in one tool of an AI assistant: it let one company read another company's document. The team fixes that tool and closes the report, but the same mistake sits in other tools. This demo is for the security engineer who has to find them. It turns the fix into a detection rule, attacks every tool to see what the rule misses, repairs the leaks and checks waiting pull requests for new copies. All tools, companies and reports are invented.

## Try it

1. Press **Reset sample data**. The headline says 7 other agent tools still leak, and the bar reads **Rule catches 1 of 7**. The open tool, **forward_thread**, shows the stolen mail and why the rule missed it.
2. Press **Turn on merge check**. It is refused, and the message names the 6 leaks the rule misses.
3. Press **Widen the rule**. The bar reads **Rule catches 7 of 7**, and a box lists each change to the rule, its reason and whether a model or plain rules chose it.
4. Press **Fix caught leaks (7)**. The seven tools read **Fixed**: the same attack is refused and the owner can still use them.
5. Press **Turn on merge check**. Under **Pull requests waiting**, #2291 can merge, and #2294 and #2297 are blocked. Press **Push the safe read** on #2297, which had brought the reported bug back, and it can merge.

## Why it is built this way

- **Attacks grade the rule.** A scan with no findings can mean safe code or a weak rule. Here each tool is run as a customer of one company with ids that belong to another, so a miss is visible. The rule is still needed: it reads a pull request without running it, and it names the line to fix.
- **An access check has to earn trust.** A check does not count if its answer is ignored, if it covers a different id, or if it asks about the agent instead of the user. Code the scanner cannot follow counts as unchecked, because a false alarm costs less than a leak.
- **A model may propose, code decides.** The model can only pick switches from a fixed list. Its rule is used only if it catches every known leak, flags no extra harmless tool and still tells the reported bug from its fix. Otherwise a plain search picks the changes, and the screen says so.
- **Fixed leaks stay as test cases.** The original code of each leak is kept, so nobody can weaken the rule while the merge check is on.

## Technical details

- Python 3.11 and FastAPI. The scanner uses Python's own `ast` module and follows ids through variables, branches, loops and helper functions in the same file.
- React 18 and TypeScript, built with Vite.
- The attacked tools are real Python functions in `src/siblinghunt/suite`, run against invented data in memory. The fix edits the flagged read in the source to use the user's identity, then attacks the result before keeping it.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint, `LLM_MODEL` is optional. Without a model the plain search answers.
- Tests: pytest for the scanner, the attacks, the refused merge check, the fix and bad model answers. Vitest for the headline and the order of the table.
- Not included: a link to a real code host or bounty platform, scanning of uploaded code, ids followed across files, nested functions or `getattr`, sign-in, storage. Visitors share one state, and it resets on restart.

```sh
docker build -t bounty-bug-sibling-hunt . && docker run -p 8080:8080 bounty-bug-sibling-hunt
```
