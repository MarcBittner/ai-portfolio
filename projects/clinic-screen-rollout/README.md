# clinic-screen-rollout

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://clinic-screen-rollout-demo.tanglement.dev

![release halted in the pilot clinic](docs/screenshot.png)

A team that runs screens in doctors' offices has to ship new software to hundreds of Android devices that nobody is standing next to. A bad release can leave exam rooms and waiting rooms dark. This demo sends a release out in small groups, stops it when devices fail, puts the old version back, and never installs while a patient is in the room. All clinics, devices and releases are invented.

## Try it

1. Leave **4.3.0 - New video player** selected and **Lab bench includes an Android 9 device** ticked. Press **Start rollout**, then **Run until a decision**. The release halts on the lab bench: the video player crashes on Android 9. No clinic was touched.
2. Untick **Lab bench includes an Android 9 device**, press **Start rollout**, then **Run until a decision**. The lab now passes. Press **Approve next ring**, then **Run until a decision**. The pilot clinic halts and every updated device goes back to 4.2.0.
3. Press **Draft support note with AI**, then click any coloured square to read that device's update log. Nothing is sent.
4. Choose **4.3.1**, press **Start rollout**, then **Run until a decision** and **Approve next ring** until the screen reads *Rollout complete*.
5. Choose **4.4.0 - Offline content pack**. **Before you ship** shows which devices are too old or too full to take it.

## Why it is built this way

- The device update logic is plain Kotlin behind a small interface for the parts only Android can do. It can be tested without a device or an emulator.
- Each step is recorded, so a device that loses its network resumes the download where it stopped.
- A ring halts when more than 3% of its devices fail, and a person approves each next ring. Machines stop a bad release; people decide to widen a good one.
- A language model may write the support note, and code checks the version, the failed count and the restore. If the check fails or the model is down, a standard template is used and the screen says so.

## Technical details

- Kotlin 1.9 on Java 21. REST API on the JDK's built-in HTTP server, Jackson for JSON.
- React 18 and TypeScript, bundled with esbuild.
- The fleet is 240 simulated devices held in memory. Visitors share it, and **Reset fleet** clears it.
- Tests (`gradle test`): resume after network loss, install held while the room is in use, halt and restore at each ring, storage and version skips, the note checks, and the API.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: an Android APK (the device side runs against a simulated host), sign-in, a database, a real MDM or push channel.

```sh
docker build -t clinic-screen-rollout . && docker run -p 8080:8080 clinic-screen-rollout
```
