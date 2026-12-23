# wallet-sdk-quickstart-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://wallet-sdk-quickstart-desk-demo.tanglement.dev

![a draft quickstart blocked at the step that registers the wallet module](docs/screenshot.png)

A team that publishes a wallet toolkit wins developers only if the first example they copy works. This desk runs that example, step by step, against the real Wallet Development Kit (WDK) and shows where it breaks. It then shows where new developers give up on each platform, and which complaints the product team should fix first. The adoption numbers and feedback are invented.

## Try it

1. The first screen has already run **Draft: placeholder seed phrase** on Ethereum. It reads **Blocked at step 3**, with the error the library returned.
2. Set **Quickstart text** to **Corrected quickstart**, set **Chain** to **TON** and press **Run quickstart**. All 6 steps pass and step 5 shows a new address.
3. Press **Check every chain**. A table runs all five texts on all four chains: 4 of 20 runs pass, all from the corrected text.
4. Open **Developer adoption** and set **Platform** to **React Native**. You see the share that reaches a first signature against the target, and the step that loses the most developers.
5. Open **Feedback to product**. On the top report press **Send to product**, then **Mark fix shipped** to get a follow-up to its reporters (nothing is sent). Press **Reproduce** to run the draft that causes it.

## Why it is built this way

- The code on screen is the code that runs, so the example cannot drift from its check.
- The draft texts carry common mistakes written for this demo. They are not the library's published documentation.
- The check needs no blockchain node: it stops at signing and verifying a message, so it is fast and does not depend on a network.
- Feedback is ranked by reporters times developers lost at that step, so a loud issue on a quiet step does not jump the queue.

## Technical details

- TypeScript on Node.js 22, Express 5, a plain HTML and JavaScript page with no build step.
- The WDK core with its EVM, Bitcoin, TON and TRON wallet modules, versions pinned. Each run makes a throwaway seed phrase and discards it.
- Only fixed snippets are run. A visitor picks a chain and a text from a list and cannot enter code.
- Tests (vitest) run the corrected text and every draft on all four chains against the real library, and cover ranking, follow-ups and input checks.
- Not included: sending a transaction, balances, sign-in, storage. Feedback status is held in memory and shared by visitors.

```sh
docker build -t wallet-sdk-quickstart-desk . && docker run -p 127.0.0.1:8080:8080 wallet-sdk-quickstart-desk
```
