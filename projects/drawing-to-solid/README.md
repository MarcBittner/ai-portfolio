# drawing-to-solid

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drawing-to-solid-demo.tanglement.dev

![A scanned part drawing with the found holes circled, next to the 3D model built from it](docs/screenshot.png)

A shop often has only a drawing of a part, sometimes a poor scan, and needs a 3D model it can change. This demo finds the holes on a 2D drawing with a small neural network, builds an editable 3D model, and lets a new version of the network serve only after it passes a test. All drawings and parts are invented.

## Try it

1. Keep **Gearbox cover (scanned paper print)** and press **Build 3D model**. Model v1 reports 9 holes. Hole 6 sits on a square mark: it is not a hole.
2. Under **Model release**, press **Run release check on v1**. It fails on the scanned set.
3. Press **Run release check on v2**, then **Promote v2**.
4. Press **Build 3D model** again. Model v2 reports 8 holes and leaves the square alone.
5. In **Features (editable)**, change the **Diameter mm** of Hole 4, press **Apply changes**, then **Download OpenSCAD** or **Download STL**.

## Why it is built this way

- The output is a list of features, not a frozen mesh. An engineer can correct one number, and the OpenSCAD file keeps those numbers as variables.
- The network only proposes holes. Ordinary code then fits each circle to the ink and rejects parts that cannot be made, such as overlapping holes.
- A model version is promoted only if it passes on clean drawings and on scans separately, so a good average cannot hide a bad group. **Roll back** returns to the earlier version.
- Drawings are generated, so the correct answer for every test drawing is known exactly.

## Technical details

- Python 3.11, FastAPI, NumPy. The network has two hidden layers and reads 25 x 25 pixel patches. Training code, including hard negative mining, is in `training/train.py`; trained weights are committed.
- Release check: 25 held-out drawings per group. Gate: recall and precision at least 97%, mean diameter error at most 1 pixel.
- Tests cover the mesh (watertight, volume matches the formula), the release rules, reading a sample in millimetres, edits, export and upload.
- Not included: reading dimension text (width and thickness are given with each drawing), front or section views, any feature other than round through holes, sign-in. The active version is shared by all visitors and resets on restart.

```sh
docker build -t drawing-to-solid . && docker run -p 8080:8080 drawing-to-solid
```
