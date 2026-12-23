# board-enablement-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://board-enablement-desk-demo.tanglement.dev

![board check screen](docs/screenshot.png)

A chip maker sends a new board and asks whether Ubuntu will run well on it. Someone has to find which parts already work, which need driver code from a newer Linux kernel, which cannot be shipped for licence reasons, and whether the result passes its tests. This desk does that and gives a go or no-go. All boards, parts, drivers and test numbers are invented.

## Try it

1. Leave **Board** on *Edge robot controller* and **Target release** on *Ubuntu 24.04 LTS (kernel 6.8)*. Press **Check hardware**. The result is NO-GO with 1 of 5 drivers ready.
2. Press **Load lab results**. The network port passes. The other four cannot be tested yet.
3. Press **Apply backport** on each of the three rows that offer it, then **Defer from release** on the camera. The result turns to GO, and **Files for the build** lists the patches and the image definition.
4. Set **Board** to *2U inference server*, press **Check hardware**, then **Load lab results**, **Add firmware** and **Apply backport**. The fast network adapter now runs but misses its speed target. Press **Apply tuning** to reach GO.
5. Set **Target release** to *HWE (kernel 6.14)*. The same board is checked again against the newer kernel, and the speed target blocks it until tuned.

## Why it is built this way

- Driver matching is a small C program that reads an alias table in the kernel's own `modules.alias` format, so real probe output can be pasted in.
- A part is only ready when both its driver and its firmware file are in the release. A backport that leaves the firmware out still adds it to the image list.
- A driver with a proprietary licence is never packaged. It blocks the release until someone records that the part is left out.
- The server keeps no state. Each visitor's choices stay in their own browser.

## Technical details

- Python 3.11 and FastAPI (`/docs`), a C11 matcher using `fnmatch`, one static page.
- Output files: a quilt `series` file, `dkms.conf` and `debian/control` for partner drivers, and an image package list for Core, Server or Desktop.
- Tests: pytest covers the matcher, each device status, the ship gate, the files and the API.
- Not included: real kernel tables, patch contents, package builds, running tests on hardware. Lab results and tuning are simulated.

```sh
docker build -t board-enablement-desk . && docker run -p 8080:8080 board-enablement-desk
```
