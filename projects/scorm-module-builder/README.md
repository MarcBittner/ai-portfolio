# scorm-module-builder

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://scorm-module-builder-demo.tanglement.dev

![storyboard, accessibility checks and test course](docs/screenshot.png)

A course developer gets a storyboard about keeping an organic farm plan up to date and must turn it into a short course that loads into a learning system and works for people with disabilities. This demo builds the course, checks it, runs it in a test system and packages it. The course content is invented.

## Try it
1. Press **Build module**. **2. Section 508 checks** shows 6 checks passed and the course opens under **3. Test LMS**.
2. In the course press **Next** three times, answer the two questions and press **Submit answers**. **What the LMS received** shows the status and score.
3. Press **Break accessibility**. Two checks fail, one names the slide, and the download is blocked.
4. Press **Reset storyboard**, **Build module**, then **Download SCORM zip**.
5. Change `standard: 1.2` to `standard: 2004` and build again to get the other package format.

## Why it is built this way
- The storyboard is plain text, so a subject expert can edit it and the course is rebuilt the same way every time.
- A failed accessibility check blocks the download, so a broken course cannot be shipped by accident.
- The test system rejects calls made out of order, which catches packaging faults before a real upload.

## Technical details
- Node 22 with no runtime dependencies.
- `src/storyboard.js` (parsing and caption timing), `src/check.js` (rules), `src/package.js` and `src/zip.js` (archive), `public/sco/` (the course inside it), `public/lms.js` (test system).
- Tests (`npm test`) cover parsing, checks and packaging. Nothing is stored.
- Not included: recorded audio (narration uses the browser's voice), testing with a screen reader or keyboard, certification against any real learning system, authoring-tool files.

```sh
docker build -t scorm-module-builder . && docker run -p 8080:8080 scorm-module-builder
```
