# SCORM Module Builder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://scorm-module-builder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A course developer writes a short online course as plain text and needs it to load into a
learning system and work for people with disabilities. This app builds the course, runs
accessibility checks on it, plays it in a test learning system and packages it as a zip.

**Live demo: [scorm-module-builder-demo.tanglement.dev](https://scorm-module-builder-demo.tanglement.dev)**

The course content is invented.

![Storyboard, accessibility checks and the course running in the test system](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scorm-module-builder/docs/main.webp)

## Try it

1. Press **Build module**. The checks list shows all 6 passing and the course opens under **3. Test LMS**.
2. In the course press **Next** three times, pick an answer to each question and press **Submit answers**. **What the LMS received** shows the status and the score.
3. Press **Break accessibility**. Two checks fail, one of them names slide 1, and the download button is switched off.
4. Press **Reset storyboard**, then **Build module**, then **Download SCORM zip**. Your browser saves a zip file.
5. In the storyboard, find the line `standard: 1.2`, replace 1.2 with 2004 and build again. The package and the test system switch to SCORM 2004.

## What it does

- **Storyboard.** Slides with bullet points, narration and a graphic, then multiple choice questions, a pass mark and three colours.
- **Six checks.** Titles, text alternatives, narration for captions, colour contrast, distinct answer choices, and a few fixed phrases in bullet points or narration that point by colour or position. Each names the WCAG criterion it relates to.
- **Test LMS.** A small SCORM run-time that shows the values the course sends and its latest calls.
- **Package.** A SCORM 1.2 or 2004 zip with the manifest, the course page, a transcript and a caption file for each slide.

![A failed check blocking the package download](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scorm-module-builder/docs/after.webp)

## Why it is built this way

- **The same storyboard gives the same package bytes.** Files are stored uncompressed in the zip with a fixed date. The limit: a change to the builder or its course templates can change the bytes.
- **A failed check or a storyboard error stops the zip download.** The server checks again when the zip is asked for and answers with status 422. The limit: when only a check fails, the build response still contains the file texts.
- **The test system refuses some bad calls.** It rejects a value written before initialising or after finishing, a raw score outside 0 to 100 and, in SCORM 1.2, an unknown lesson status. The limit: other keys are not checked.

## Architecture

```mermaid
flowchart LR
  S[Storyboard text] --> P[Parser]
  P --> C[Accessibility checks]
  P --> B[Package builder]
  C --> G{All passed?}
  B --> G
  G -->|yes| Z[SCORM zip]
  B --> T[Course in test LMS]
```

## Stack

| Part | Used |
|---|---|
| Server | Node 22, built-in HTTP module, no runtime dependencies |
| Web page | Plain HTML, CSS and JavaScript |
| Zip | Written by the project, using the Node.js CRC function |
| Tests | Node.js test runner |

## Run it

You need a recent release of Node 22. The tests also use Python 3 to open the zip.

```sh
cd projects/scorm-module-builder
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server does not save storyboards. It reads one, builds, and answers.
- **Limits:** a storyboard over 64 KB is refused. The graphic names are field, records, inspection and label.
- **Narration:** press **Play narration** to hear it in the browser's speech voice, if the browser has one. There is no recorded audio.
- **Accessibility:** the checks cover part of Section 508. They do not replace testing with a screen reader or keyboard by a person.
- **Tests:** parsing, checks, packaging, the test system and the server.
- **Not included:** certification against a real learning system and authoring tool files.
