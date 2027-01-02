# Which printed labels must a person check?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://label-print-release-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?logo=opencv&logoColor=white)](https://opencv.org/)

A quality inspector looks at every printed label before a medical device lot ships. This app compares
each label with the approved one, passes it only when every test allows, and shows the person the rest, with
the place and the reason.

**Live demo: [label-print-release-check-demo.tanglement.dev](https://label-print-release-check-demo.tanglement.dev)**

Made-up device and labels. The photos are drawn and distorted by a program; no camera was used.

![240 labels checked: the two counts and one held label with the place marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/label-print-release-check/docs/screenshot.png)

## Try it

1. Press **Check the labels** with **Middle** chosen. You read **Passed by the camera: 185** and **For a person: 55**.
2. Read the first held label: the 4th digit of the expiry date does not match, with a box on it. Press **Next**.
3. Choose **Loose**. Now 28 of the 60 bad labels get through. Press **See what got through (28)**.
4. Press **Inspection record** for a CSV file with one line per label.

**Show me in 4 steps** walks the same path. **Reset sample data** returns to the first screen.

## What it does

It reads what each label says, measures how well it is printed, and sends anything it cannot tell (no straight view, glare, unreadable code) to a person. Of the 240, 60 are bad (ten each of six faults), far more than on a real line. 60 of the 180 good ones are odd but good.

| Setting | Bad let through | Good sent to a person | The page says up to |
|---|---|---|---|
| Loose | 28 of 60 | 0 of 180 | 59 in 100 |
| Middle | 13 of 60 | 8 of 180 | 1 in 3 |
| Strict | 9 of 60 | 24 of 180 | 1 in 4 |

These are poor figures for a release check, and they stay. Wrong codes and old artwork are held at every setting. What gets through is faint damage, such as a partly filled character or a pale band.

The last column is the share of bad labels that could truly slip through: the exact binomial bound, one-sided 95 percent. Even none missed in 60 would allow 4.9 percent. Labels of one roll share faults, so the true range is wider.

## Why it is built this way

- **Content has no setting.** The 2D code (Data Matrix) is split by its GS1 identifiers, its check digit tested, and compared with the lot record. Each printed character is compared with the one it should be.
- **A readable code proves nothing about print.** Error correction reads through damage, so the code's squares are also compared one by one.
- **The limits were set on other labels.** Four practice rolls of 30 set them, by rules in `calibrate.py`. They were committed before the six page rolls of 40 were drawn with another seed.
- **The checker cannot see the answers.** It imports nothing from the label maker. A test watches every file it opens.
- **There is something exact to compare with.** So a person can be shown the place and the reason. A trained model would need hundreds of real faulty labels, so there is none.

![A bad label that got through, marked where the check came closest](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/label-print-release-check/docs/detail.png)

The reason names the place and what should be there. It does not name what is printed instead: the check's best guess was often wrong, for example a B taken for a D.

## Who runs it this way

Only the last two addresses opened from the build machine. The others were read through search results.

- [21 CFR 820.45](https://www.law.cornell.edu/cfr/text/21/820.45): labeling is examined for accuracy before release.
- [21 CFR 801.40](https://www.law.cornell.edu/cfr/text/21/801.40): the device identifier in plain text and machine-readable form.
- [FDA on the quality rule](https://www.fda.gov/medical-devices/postmarket-requirements-devices/quality-management-system-regulation-qmsr): in force since February 2, 2026, taking in ISO 13485:2016.
- [Printer-integrated label inspection](https://www.vision-systems.com/factory/consumer-packaged-goods/article/14205546/printer-integrated-label-inspection-system-helps-improve-labeling-speed-and-accuracy): the same shape in use.
- [OpenCV findTransformECC](https://raw.githubusercontent.com/opencv/opencv/4.x/modules/video/include/opencv2/video/tracking.hpp) with a homography.
- [zxing-cpp](https://raw.githubusercontent.com/zxing-cpp/zxing-cpp/master/README.md): Data Matrix ECC200.

## Architecture

```mermaid
flowchart LR
  G[make_labels.py] --> P[photos]
  G --> T[answers]
  A[artwork.py and record] --> M[measure.py]
  P --> M --> J[measurements]
  C[calibrate.py, practice rolls] --> L[limits.json]
  J --> D[decide.py]
  L --> D --> S[server.py]
  T --> S
  S --> B[page]
```

Measuring ran beforehand. The server applies the limits at each press.

## Stack

| Layer | Choice |
|---|---|
| Measuring | Python 3.11, opencv-python-headless, numpy, zxing-cpp, Pillow |
| Live server | Python 3.11 standard library |
| Page | HTML, CSS, JavaScript |
| Tests and container | pytest, ruff, Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/label-print-release-check
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m labelcheck.server
```

Then open http://localhost:8080. To redraw: `python -m labelcheck.build practice /tmp/p`, `python -m labelcheck.calibrate /tmp/p`, `python -m labelcheck.build roll 1` to `6`, then `build shrink`.

## Technical details

- **Disturbances, drawn at random:** blur 0.4 to 1.3 px, noise 2 to 7 grey levels, corners moved up to 2 percent, rotation up to 3 degrees (tilted 5 to 8), light falling 0 to 12 percent (uneven 22 to 34), ink spread -0.4 to 0.6 px (heavy 0.7 to 1), JPEG 65 to 90, brightness 0.88 to 0.95, print offset up to 1.5 px (shifted 2.7).
- **Fault strength:** broken 0.35 to 1, sign 0.45 to 1, pale 0.3 to 0.7, smear 0.3 to 0.85, where 1 is complete.
- **Privacy:** no sign-in, no upload, no access log. Nothing a visitor does is stored.
- **Limits:** drawn photos are easier than real ones. No ISO grade of the 2D code, which needs a calibrated device.
- **Assumptions:** a flat label, one per photo. The device number uses the GS1 prefix for examples.
- **Data and tests:** all made up; tests draw their own labels and recount the page from the files.
- **Left out:** upload, live camera, trained model, language model, order desk and dashboard.
- **Main choice:** comparison with approved artwork. Not taken: a trained anomaly model.
- **At ten times the size:** measuring takes under half a second a label, so rolls run side by side; the held list would need pages and a database.
- **Data held:** in the container only; no personal data, so no data protection duty arises.
