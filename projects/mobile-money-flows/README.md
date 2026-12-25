# Mobile Money Flows

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mobile-money-flows.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Swift](https://img.shields.io/badge/Swift-F05138?logo=swift&logoColor=white)
![SwiftUI](https://img.shields.io/badge/SwiftUI-0D96F6?logo=swift&logoColor=white)

A customer presses Send on their phone and the signal drops. Did the money leave? If the app
guesses, they may pay twice, or think they paid when they did not. This demo shows a banking
app's sign-up, card and transfer screens, and lets you break the network.

**Live demo: [mobile-money-flows.demo.tanglement.ai](https://mobile-money-flows.demo.tanglement.ai)**

All people and money are invented.

![A sent transfer after a lost reply, with one debit on the bank ledger](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mobile-money-flows/docs/main.webp)

## Try it

1. Press **Continue**, type `246810` in **6-digit code** and press **Verify**. You see a balance of $2,483.00.
2. Type `send 40 to Aina for dinner` under **Or just say it**, press **Fill in for me**, then **Review**. The transfer is filled in but not sent.
3. Choose **Bank gets it, reply is lost (once)**, then press **Confirm and send**. The screen says "Sent", the ledger shows one debit and the request list shows the app asking what happened.
4. Press **Send another**, pick Ben in **Pay**, enter 12.50 in **Amount** and press **Review**. Choose **Offline** and press **Confirm and send**: it says "Not sent". Choose **Good** and press **Try again**: the ledger shows 2.
5. Press **Done**, then **My card**. Choose **Offline** and press **Freeze card**. The card returns to active and the screen says it could not be frozen.

## What it does

The phone on the page moves through these parts.

| Part | What it does |
|---|---|
| Open your account | Takes a name and a mobile number |
| Enter your code | Takes the fixed demo code |
| Home | Balance, reward points, send money, card, and a box for a sentence |
| Send money | Person, amount and note |
| Check before you send | Confirm or edit |
| Sending, Checking with the bank | Waiting for an answer |
| Sent, Not sent, Not confirmed yet | The result the app shows, and what to do next |
| Sign in again | Shown when the bank rejects a send because the session has expired |
| My card | Freeze or unfreeze |

## Why it is built this way

- **One key per reviewed transfer.** A retry sends the same key, and the bank returns the first receipt instead of taking the money again. The limit: reviewing the same details afresh makes a new key.
- **A lost reply is a question.** The app looks the key up before it offers a retry. If that lookup fails, the screen says the result is unknown and offers **Check again**. The limit: the bank here is simulated.
- **The transfer is saved before it is sent.** On the next launch the app asks the bank about a saved transfer. The limit: the web demo only imitates closing the app, and the phone code does not check that the save worked.
- **The assistant only drafts.** It fills in the form and a person confirms. The limit: it is a few rules that know three names, not a language model.

![An offline transfer shown as not sent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mobile-money-flows/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[Web page] --> S[Swift server]
  S --> C[MoneyCore flow]
  I[SwiftUI screens] --> C
  C --> B[Simulated bank]
  C --> P[Saved pending transfer]
```

## Stack

| Layer | Choice |
|---|---|
| Core | Swift, with async/await and actors |
| Phone screens | SwiftUI, one UIKit amount field, Keychain and Face ID |
| Web stand-in | A small Swift server and one HTML page |
| Tests | XCTest |

## Run it

Needs Docker. Run this from `projects/mobile-money-flows`, then open http://localhost:8080.

```bash
docker build -t mobile-money-flows .
docker run --rm -p 8080:8080 mobile-money-flows
```

With Swift 6 installed, the same folder also builds and tests without Docker.

## Technical details

- **Shared core:** the screen state, the move between screens, the bank protocol and the simulated bank are in `Sources/MoneyCore`. The web page draws the state that the Swift code returns.
- **Limits:** one transfer can be at most $5,000, and the amounts sent to the bank are whole cents.
- **Data:** the bank is in memory, so a server restart empties it. The server keeps up to 300 sessions and drops the least recently used.
- **Tests:** they cover amount parsing, a second tap, a lost reply, offline retry, relaunch, an expired session, a new key after an edit, a declined transfer, the assistant and card rollback.
- **Not included:** the files in `ios/` are not compiled or tested by this project's CI, which runs Linux, and there is no Xcode project file. The Face ID button on the web page only imitates the check.
