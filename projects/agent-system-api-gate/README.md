# Agent API gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-system-api-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Kotlin 2.0](https://img.shields.io/badge/Kotlin-2.0-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org/)
[![Java 21](https://img.shields.io/badge/Java-21-437291)](https://openjdk.org/)

A phone with an AI agent needs a system service that reads the screen and taps for its owner. One slip between SELinux, the permission files and the Java code, and the phone does not boot, or a downloaded game can tap too. This page reads such a change to Android and shows who can really call each method.

**Live demo: [agent-system-api-gate-demo.tanglement.dev](https://agent-system-api-gate-demo.tanglement.dev)**

The phone, the apps and the change are invented.

![Who can call each method of the agent service, and the layers one call passes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-system-api-gate/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The verdict says the phone does not finish booting. In the row `performTap`, press **Open** under **Any installed app**: the three layers each let the call pass, and the last one names the line.
2. Under **Build type** choose **userdebug**. The fault "Agent cannot find the service on a user build" disappears, because its rule exists only on bench phones. Go back to **user**.
3. At "performTap() checks the wrong caller", press **Show a fix**, then **Apply this fix**. The red fields turn to **Kept out**.
4. Do the same for the other four faults. The verdict ends at "Can go in".
5. Open `system.prop` under **The change**, write `log` instead of `enforce` and press **Check my edit**. The phone would boot, and a new fault says what that costs.

## What it does

| Part | What it does |
|---|---|
| Verdict | Says whether the change builds, boots and gives the access the contract asks for |
| Who gets in | One field per method and caller: gets in, kept out, open, locked out |
| What is wrong | Faults in the order a phone would show them, with file and line |
| Show a fix | A small edit, judged again before you see it |
| The change | Edit the files, load your own, take the result as a patch |

## Why it is built this way

- **It reads the real files.** AIDL, Java, `.te`, `service_contexts`, `seapp_contexts`, `Android.bp`, manifests, allowlists and properties. The limit: the platform policy behind them is a reduced one written for this demo, not the one in your tree.
- **It follows the caller's identity through the Java code.** A check after `clearCallingIdentity()`, an answer that is ignored, or a check inside a posted lambda does not count. The limit: it follows helpers in the same class only, and Kotlin services are not read.
- **The SELinux reader was compared with the real compiler.** On 1500 random policies, each for two builds, it agreed with checkpolicy 3.5 on which are refused and what the others allow. The limit: one form of neverallow is left out, and the comparison script says why.
- **A fix has to pass the same gate.** With `LLM_GATEWAY_URL` set, a model writes the fix first. It is refused if the fault stays, a stranger gets in, the contract changes or a new fault appears. A fixed rule then takes over. The page says who wrote it. The limit: the gate does not compile the code.

![A fix for the tap method, moved in front of the cleared identity](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-system-api-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page, holds the files] --> S[Server.kt]
  S --> G[Gate.kt: contract against access]
  G --> P[Policy.kt: SELinux]
  G --> K[Packages.kt: apps, permissions, allowlists]
  G --> C[ServiceCode.kt: caller identity]
  S --> F[Fixes.kt and ModelFix.kt]
  F --> G
  F -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Kotlin 2.0 on Java 21, the HTTP server of the JDK |
| Reading Java | JavaParser |
| Page | HTML, CSS and JavaScript without a framework |
| Tests | kotlin.test, and checkpolicy for the comparison |
| Container | Docker |

## Run it

Needs Java 21 and Gradle 8.

```bash
cd projects/agent-system-api-gate
gradle test jar
java -jar build/libs/app.jar
```

Then open http://localhost:8080. The comparison also needs m4 and checkpolicy:

```bash
python3 tools/compare_with_checkpolicy.py 1500 7
```

## Technical details

- **Privacy:** the files stay in the browser tab. The server holds them in memory for one request. With a gateway set, **Show a fix** sends them to that model.
- **Limits:** 60 files, 400 kB and 10 seconds for a check. Signing is read as platform key or another key. Roles and app-ops are not evaluated. What is not read is listed, and the verdict then stays open.
- **Base policy:** `src/main/resources/base` holds the reduced rules.
- **Data:** the sample is 15 files.
- **Tests:** cases worked out by hand for the access rules, each fix, the fallback from the model and the patch under `git apply`.
- **Left out:** CTS, vendor services over HwBinder, native services and the rights an agent gains inside other apps.
- **Main choice:** reading the sources before a build. The other option, tests on a flashed phone, finds one fault per flash and misses the silent ones.
- **At ten times the size:** read the compiled policy of the real tree instead of the reduced one, and run as a check on each change in review.
- **People's data:** none is held. On a real phone this service reads messages and screens, so consent and a record of each action belong to the product.
