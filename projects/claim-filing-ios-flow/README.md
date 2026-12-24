# File a property claim from a phone, once

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claim-filing-ios-flow-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Swift 6](https://img.shields.io/badge/Swift-6-F05138?logo=swift&logoColor=white)](https://www.swift.org/)
[![SwiftUI](https://img.shields.io/badge/SwiftUI-iOS_17-0A84FF?logo=swift&logoColor=white)](https://developer.apple.com/swiftui/)
[![UIKit](https://img.shields.io/badge/UIKit-amount_field-555555?logo=apple&logoColor=white)](https://developer.apple.com/documentation/uikit)

A policyholder photographs a flooded kitchen, taps Submit, and the signal drops. Did the claim
arrive? If the app guesses, the insurer gets two claims or none. This is the claim form of an
iPhone app, written in Swift, with a claims service you can break to see what the person is told.

**Live demo: [claim-filing-ios-flow-demo.tanglement.dev](https://claim-filing-ios-flow-demo.tanglement.dev)**

All people, claims and money are invented.

![A received claim, one record on the service, and the repeated request under the same key](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-filing-ios-flow/docs/main.webp)

## Try it

1. Press **Fill in from my words**. With the box empty it reads the grey example. **Cause** shows water, **Where** kitchen, **When** last night, and the cost 1200.
2. Press **Review claim**, choose **Claim saved, reply lost (once)**, then **Submit claim**. You get claim number CLM-1042. **Claims on the service** shows 1, and two requests carry the same key.
3. Press **New claim**, fill the form again, press **Review claim**, choose **Phone is offline**, then **Submit claim**. The screen says the claim has not left the phone. Choose **Working** and press **Send now**.
4. Press **New claim**, fill and review again, choose **Backend renamed a JSON field**, and press **Submit claim**. The app names the missing field and shows no claim number. Choose **Working** and press **Send now**.
5. Press **New claim**, type `The ceiling is dripping from the flat upstairs, maybe 2000 dollars`, and press **Ask an AI model to fill it in**. It can take a minute. The screen says which model answered and what to check.

## What it does

| Part | What it does |
|---|---|
| Claim form | Drafts cause, place, time and cost from one sentence, then lists what is missing |
| REST client | Signs in, posts the claim, refreshes an expired token, retries server errors and lost replies |
| Saved claim | Holds the claim and its key until the service gives a readable answer or rejects it |
| Claims service | An in-memory stand-in that can expire tokens, fail, lose a reply or rename a field |

## How the AI is kept honest

- **A place or time has to be in your words.** A model value that the sentence does not contain is dropped and the screen says so. The limit: a word you did write can still be the wrong one.
- **A cost has to be an amount you wrote.** A figure the model makes up is not copied to the form. With two amounts, the field stays blank for you to fill.
- **The model's cause is marked.** It may read "dripping" as water where the rules find no cause, and the screen asks you to check it. It can be wrong.
- **You submit, not the model.** The draft only fills the form, and a review screen comes before sending. If no model answers, built-in rules draft it.

![The app refusing to show a claim number it could not read](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-filing-ios-flow/docs/unreadable-reply.webp)

## Architecture

```mermaid
flowchart LR
  UI[SwiftUI screens or web page] --> Flow[ClaimFlow view model]
  Flow --> Drafter[Drafter: rules and checks]
  Drafter -. web page only .-> Model[language model]
  Flow --> Outbox[saved claim]
  Flow --> API[ClaimsAPI]
  API --> Transport{HTTPTransport}
  Transport --> Demo[in-memory claims service]
  Transport -. iPhone .-> URLSession
```

## Stack

| Layer | Choice |
|---|---|
| Language | Swift 6, async/await and actors |
| Screens | SwiftUI, with one UIKit amount field |
| Networking | `HTTPTransport` protocol, `URLSession` on the phone |
| Tests | XCTest |
| Demo server | A small Swift HTTP server with no third-party packages |

## Run it

You need Docker.

```sh
docker build -t claim-filing . && docker run --rm -p 8080:8080 claim-filing
```

Then open http://localhost:8080. Run the tests with
`docker run --rm -v "$PWD:/src:ro" -w /src swift:6.0-noble swift test --scratch-path /tmp/build`.

## Technical details

**Layout.** `Sources/ClaimCore` holds the models, the REST client, the view model, the drafter and the stand-in service. `ios/` holds the SwiftUI screens, the UIKit field, the `URLSession` transport and a file that saves the unsent claim. `Sources/ClaimServer` runs the same core for the browser page.

**Retries.** One key is made for each reviewed claim and sent as `Idempotency-Key`. A timeout or a 5xx is tried three times. A 401 refreshes the token once. This protects against duplicates when the real service honours the key.

**Privacy.** The demo keeps claims in memory, per browser visit. The text you send to the AI button goes to a shared gateway, so type invented details.

**Tests.** XCTest covers the token refresh, the repeated key, a lost reply, offline sending, a renamed field, a rejected claim, a double tap, money parsing and the model checks.

**Not included.** There is no Xcode project, photo upload or App Store build. CI runs on Linux, so the files in `ios/` are not compiled or tested there. The address in `ios/ClaimApp.swift` is a placeholder. On the phone the draft uses the built-in rules.
