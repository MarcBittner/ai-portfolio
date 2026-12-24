import { makeStore, raceTwoAreas } from "../src/client/store";

test("the unguarded reducer shows the late reply, the guarded one drops it", async () => {
  const store = makeStore();
  await raceTwoAreas(store.dispatch, (areaId, delayMs) =>
    new Promise((done) => setTimeout(() => done(areaId === "coast" ? 1 : 2), delayMs / 100)));
  const { naive, guarded } = store.getState().lab;
  expect(naive.wanted).toBe("coast");
  expect(naive.shown?.areaId).toBe("mountain");
  expect(guarded.shown?.areaId).toBe("coast");
  expect(guarded.log).toContain("mountain: dropped as stale");
});
