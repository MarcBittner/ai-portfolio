# Native Action Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://native-action-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C++20](https://img.shields.io/badge/C%2B%2B20-00599C?logo=cplusplus&logoColor=white)
![CMake](https://img.shields.io/badge/CMake-064F8C?logo=cmake&logoColor=white)

An AI model that can act inside a design tool can also wreck a file. This C++ service stands
between the model and the document. It checks every action the model asks for, and applies
all of them or none.

**Live demo: [native-action-gate.demo.tanglement.ai](https://native-action-gate.demo.tanglement.ai)**

The poster and the model replies are made up. No AI model runs here.

![Two actions committed and the headline changed on the poster](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/native-action-gate/docs/main.webp)

## Try it

1. Press **Take the tour**, or pick a request under **1. Pick a request**.
2. Press **Run through the gate** on **A clean edit**. The headline changes on the poster.
3. Pick **Half good, half not** and run it. One action is fine, one touches a locked layer, and nothing changes.
4. Pick **A delete that needs a yes** and run it. Press **Approve and run**, and the draft note goes.
5. Press **Run all cases** to check every saved reply against its expected verdict.

## The checks, in order

| Check | Refuses |
|---|---|
| parse | broken or oversized JSON, repeated keys, deep nesting |
| tool | a tool that does not exist |
| schema | a missing, extra, mistyped or out-of-range field |
| capability | an action the session has no permission for |
| precondition | a missing or locked layer, or the wrong kind of layer |
| result | a layer off the page, text that does not fit, text too faint to read |
| approval | nothing: deleting and exporting wait for a person |

![A reply refused as a whole because one action touches a locked layer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/native-action-gate/docs/after.webp)

## Why it is built this way

- **The reply is data from an untrusted source.** It is parsed once, with limits on size and depth, and only listed tools with listed fields get through.
- **All or nothing.** Actions run on a copy of the document. One refusal drops the copy.
- **The result is checked too.** A well-formed action can still leave a page nobody can read.
- **Records without content.** A step records the tool, the layer, the check and the verdict. It does not record the text that was written.
- **No state on the server.** Every run starts from the same poster, so visitors cannot disturb each other.

## Run it

Needs a C++20 compiler, CMake 3.25 and nlohmann-json 3.11. Linux or macOS. Run from this folder.

```bash
cmake -B build && cmake --build build && ctest --test-dir build
./build/action-gate          # http://localhost:8080
./build/action-gate eval     # the saved cases, as JSON
```

## Technical details

- **API:** `GET /api/cases`, `POST /api/run` with `reply`, `grants` and `approved`, `GET /api/eval`, `GET /health`. A bad request names the field.
- **Server:** POSIX sockets with a fixed pool of `std::jthread` workers, a bounded queue, a five second limit on reading a request and a clean stop on SIGTERM.
- **Tests:** built with AddressSanitizer and UndefinedBehaviorSanitizer. They cover the checks, the request errors and 20,000 damaged replies.
- **Text fit:** estimated from the number of characters and the font size, not measured with a font.
- **Not included:** a real model, a real editor, sign-in, TLS inside the service and Windows support.
