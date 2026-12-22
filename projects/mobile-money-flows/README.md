# mobile-money-flows

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://mobile-money-flows-demo.tanglement.dev

![a sent transfer, one debit on the bank ledger, and the lookup that found it after a lost reply](docs/screenshot.png)

A customer presses Send on their phone and the signal drops. Did the money leave? If the app guesses, they either pay twice or think they paid when they did not. This demo is a banking app's sign-up, card and transfer screens, written in Swift, where you can break the network and see what the customer is told. All people and money are invented.

## Try it
1. Press **Continue**, type `246810` in **6-digit code**, and press **Verify**. You see a balance of $2,483.00.
2. Type `send 40 to Aina for dinner` in the box under **Or just say it**, press **Fill in for me**, then **Review**. The transfer is filled in but not sent.
3. Choose **Bank gets it, reply is lost (once)**, then press **Confirm and send**. The screen says **Sent**. **Debits on the bank ledger** shows 1, and the request list shows the app asking the bank what happened.
4. Press **Send another**, pick Ben in **Pay**, enter `12.50` in **Amount**, press **Review**, choose **Offline**, and press **Confirm and send**. It says **Not sent** and that nothing left the account. Choose **Good** and press **Try again**: the ledger shows 2.
5. Press **Done**, then **My card**. Choose **Offline** and press **Freeze card**. The card stays **ACTIVE** and the screen says it could not be frozen.

## Why it is built this way
- **One key per reviewed transfer.** Every retry sends the same key, so the bank can return the first receipt instead of taking the money again. Editing the transfer makes a new key.
- **A lost reply is a question, not a failure.** The app looks the key up before it offers anything. If it cannot reach the bank, the screen says the result is unknown and offers only **Check again**.
- **The transfer is saved before it is sent.** If the app is killed mid-send, the next launch asks the bank about the saved transfer first.
- **The assistant only drafts.** It fills in the form. A person still reviews and confirms. When a sentence has two amounts or two names, it asks.

## Technical details
**Stack.** Swift 6, async/await and actors. `Sources/MoneyCore` holds the screen state machine, the coordinator that moves between screens, the bank protocol and a simulated bank. `ios/` holds SwiftUI screens, one UIKit amount field, a Keychain store and Face ID sign-in over that same core. `Sources/MoneyServer` is a small Swift server for Linux, with no dependencies, that runs the same core so it can be tried in a browser. The web page only draws the state the Swift code returns.

**Tests.** XCTest covers exact money parsing, the double tap, a lost reply, offline retry, both kinds of relaunch, an expired session, a new key after an edit, a declined transfer, the assistant, and card rollback.

**Not included.** The files in `ios/` are not compiled or tested here, because this project's CI runs on Linux. There is no Xcode project file. The web page is a stand-in for the phone, its Face ID button only simulates the check, and the sign-up code is fixed. The assistant is a few rules, not a language model. The bank is in memory, so nothing is kept when the server restarts.

**Run it.**
```sh
docker build -t mobile-money-flows . && docker run --rm -p 8080:8080 mobile-money-flows
```
