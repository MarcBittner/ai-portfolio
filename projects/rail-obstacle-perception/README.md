# rail-obstacle-perception

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://rail-obstacle-perception-demo.tanglement.dev

![a person detected on the track in fog, with the release gate beside it](docs/screenshot.png)

A self-driving rail vehicle needs a long way to stop. It has to notice a person, a truck or a fallen rock on the track early enough, in fog and at night as well as on a clear day. This demo shows what a detector sees from the front of the vehicle, whether it can stop in time, and whether a newly trained model is good enough to replace the old one. All camera and lidar data is invented by a simulator.

## Try it

1. Open the page. **Condition** is *fog*, **Obstacle** is *person* at 70 m, **Model** is *v2*. The red box and the **EMERGENCY** banner say a person is closer than the vehicle can stop from.
2. Set **Model** to *v1: trained on clear days*. On the same scene it reports debris that is not there.
3. With v1 selected, press **Run approach**. It confirms the person too late to stop. Set **Model** back to *v2* and press **Run approach** again: it confirms the person far earlier and stops in time.
4. Read **Release gate**. v2 is far better than v1, and it is still held, because it finds under 90% of obstacles in fog.
5. In **Data mining**, tick two rows and press **Build dataset version**. You get a named set of frames to label next, counted by condition.

## Why it is built this way

- One failing weather condition blocks a release. An average across conditions would hide that v2 is still short in fog.
- Lidar is fused with the camera. It reports an obstacle as *unclassified* when the camera misses it, because braking does not need a name. Its range shrinks in fog and rain, so it cannot cover a weak camera model there.
- v2 learned from frames picked without labels: the ones where lidar and v1 disagreed or v1 was unsure. That is how to spend a labelling budget on the hard cases.
- The detection threshold was chosen on separate validation frames, so the test numbers were not tuned on the test set.

## Technical details

- **Model:** a small encoder-decoder segmentation network in PyTorch (about 120k parameters, 160x96 input). Exported to ONNX and served with ONNX Runtime on one CPU thread. A test checks the two give the same output.
- **Range:** distance comes from the bottom of the detected shape on a flat ground plane, replaced by the lidar range when both see it.
- **Tracking:** an obstacle counts once it appears in 2 of the last 3 frames.
- **Braking:** 0.5 s reaction time and 1.0 m/s² deceleration, both fixed assumptions.
- **Scores:** 300 frozen simulated frames per condition. `python scripts/score.py` rebuilds them, `python scripts/operating_point.py` shows the threshold sweep, `python scripts/train.py` retrains both models on a CPU.
- **Server:** Python 3.11, FastAPI (`/docs`), one plain HTML page.
- **Tests:** pytest for the renderer, range estimate, fusion, tracker, release gate, API, ONNX parity and the published scores.
- **Not included:** real sensor data, radar, pose estimation, curved or graded track, TensorRT or edge hardware. Simulated frames are far easier than a real railway, so the scores say nothing about real performance.

```sh
docker build -t rail-obstacle-perception . && docker run -p 8080:8080 rail-obstacle-perception
```
