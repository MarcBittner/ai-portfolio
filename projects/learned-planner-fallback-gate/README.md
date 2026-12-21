# learned-planner-fallback-gate

A robot cell plans a two-leg path from one corner of a work area to the other, around four obstacles. A classical planner checks 441 candidate via-points and always finds the shortest safe path, but it is slow. A small neural network looks at the scene and proposes a via-point, then a 25-check local search repairs it. That is fast, but it sometimes fails. A second model predicts, before the cell commits, whether the learned plan will be collision-free. Its confidence is calibrated, and it decides when the cell falls back to the classical planner.

**Live:** https://learned-planner-fallback-gate-demo.tanglement.dev. The data is simulated fleet logs.

## Try it in three minutes

1. Press **Generate logs, train, calibrate**. The page builds scenes, labels them with the classical planner, trains the planner and the feasibility model, and fits a temperature on held-out logs. The offline table shows how often the learned plan works, the ranking quality (AUC) and the calibration error before and after temperature scaling.
2. In **Evaluate in the loop**, move the threshold. The table compares three policies: learned only, classical only, and gated. A *silent failure* is a learned plan the gate trusted that then collides. The curve shows success against the share of learned plans used.
3. Switch the data to **new cell layout**. The learned plan fails far more often, the offline AUC drops, and the gate falls back almost every time. Some silent failures remain, and the table says so.
4. Read **Failure modes**: which scene types the learned plan fails on, how confident the gate was there, and where silent failures come from.
5. Click an example scene. Dashed green is the classical plan; the solid line is the learned one. The panel gives the confidence before and after calibration and the decision.

## Why it is built this way

- The learned parts propose and predict; geometry decides. Collision checks, the classical search and the success labels are plain code.
- Confidence is calibrated on logs the models never saw, and the offline metrics are reported next to the in-loop result so you can see when one predicts the other.
- The gate is judged on the cost it avoids (collision checks per scene) and the safety it keeps, not on accuracy alone.
- Everything is deterministic from a fixed seed.

## Run it

```bash
cd projects/learned-planner-fallback-gate
pip install -e ".[dev]"
uvicorn fallbackgate.api:app --port 8061      # open http://127.0.0.1:8061
pytest -q
```

## Technical details

- Scenes: four circles in a unit square, start (0.05, 0.05), goal (0.95, 0.95), clearance margin 0.012. Training logs use uniformly placed obstacles; the shifted split clusters larger obstacles around the diagonal.
- Classical planner: exhaustive search over a 21x21 via-point grid (441 checks).
- Learned planner: numpy MLP (12 inputs, 64 tanh units, 2 outputs) trained by imitation on 3000 classical plans, then a 5x5 local search at 0.05 spacing (25 checks).
- Feasibility model: numpy MLP on scene, proposed via-point, nearest-obstacle gap and straight-line clearance; binary cross-entropy; temperature scaling fitted on 500 separate logs.
- Splits: planner 3000, feasibility 2000, calibration 500, fleet test 1000, shifted test 1000.
- Stack: Python, numpy, FastAPI. The models are small enough to train at start-up in well under a minute.
