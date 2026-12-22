# scorm-module-builder

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Node 22](https://img.shields.io/badge/node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org)
[![JavaScript](https://img.shields.io/badge/JavaScript-ES%20modules-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![SCORM](https://img.shields.io/badge/SCORM-1.2%20%7C%202004-1d6b43)](https://adlnet.gov/projects/scorm/)

An eLearning developer is handed a storyboard and has to deliver a module that plays in the LMS, records the score and can be used by everyone. This tool does that round trip in one page: storyboard in, accessibility checks, a test run in a small LMS, SCORM package out. The sample course is a short microlearning module on keeping an organic farm's system plan current; its content is illustrative, not official guidance.

**Live:** see the link in the repository's project list.

## Try this

1. **Build module.** Click through three animated slides. **Play narration** reads the slide in the browser's voice and shows timed captions.
2. **Answer the questions.** "What the LMS received" shows the status, score and every SCORM call.
3. **Break accessibility.** A graphic loses its alt text and the accent colour gets too pale. Two checks fail, name the slide, and the download is blocked.
4. **Reset**, then **Download SCORM zip**. Change `standard: 1.2` to `2004` to build the other edition.

## What it covers

- **Authoring from a storyboard.** Slides, narration, graphics with alt text, quiz questions and feedback in plain text, rendered through one course template.
- **Multimedia.** Inline SVG graphics with CSS animation (off when the viewer asks for reduced motion), WebVTT captions and an HTML transcript generated from the narration.
- **SCORM packaging.** `imsmanifest.xml` for 1.2 or 2004, one self-contained course page, bookmarking, score and pass or fail.
- **Testing.** A run-time stand-in that rejects out-of-order calls and invalid values.
- **Section 508.** Automated checks for titles, text alternatives, captions, contrast, answer labels and instructions that rely on colour or position.

## Limits

The narration is the browser's speech voice, not a recorded or edited audio track, and the package ships captions as separate files. The checks are a first pass; screen reader and keyboard testing by a person is still needed. The test LMS is not a certification of behaviour in Blackboard, Moodle or any other LMS.

## Technical details

Node 22, no runtime dependencies. `src/storyboard.js` parses and times captions, `src/check.js` holds the rules, `src/package.js` and `src/zip.js` build the archive, `public/sco/` is the course that ships inside it, `public/lms.js` is the test LMS. Nothing is stored; storyboards are limited to 64 KB.

```bash
cd projects/scorm-module-builder
npm test
npm start    # http://localhost:8080
docker build -t scorm-module-builder . && docker run -p 8080:8080 scorm-module-builder
```
