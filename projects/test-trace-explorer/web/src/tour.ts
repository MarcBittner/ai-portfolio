import { fresh } from "./App";
import type { View } from "./view";

interface Step { title: string; text: string; target: string; cursor?: number; view: () => View }

const firing = (p: Partial<View>): View => ({ ...fresh("firing"), ...p });
const lined: Partial<View> = { compare: true, align: "Valve command" };

export const TOUR: Step[] = [
  { title: "Today's firing", text: "Chamber pressure, the valve and vibration for Run 15. Something rough happens about eleven seconds in.", target: "#plots", view: () => firing({}) },
  { title: "Lay a good run over it", text: "Run 14 is dashed. The two were started at different moments, so they are lined up on the valve command.", target: "#plots", view: () => firing(lined) },
  { title: "Zoom to the valve", text: "Both runs command the valve at the same instant. Today it moved about 0.3 s late.", target: "#plots", cursor: 3.2, view: () => firing({ ...lined, t0: 2.6, t1: 4.6 }) },
  { title: "Calculate a channel", text: "Pressure drop across the injector, computed in the browser from two channels. Change the formula below the plots and plot your own.", target: "#plots", view: () => firing({ derived: [{ id: "d1", expr: "p_inlet - p_chamber" }], panels: [["d1"], ["p_chamber"]] }) },
  { title: "Where the runs part", text: "The list names each channel that leaves the good run, earliest first. Press one to go there.", target: "#differs", view: () => firing(lined) },
  { title: "2,000 series at once", text: "Every strain gauge on one plot. One behaves unlike the rest and is drawn in orange. Press its name to go there.", target: "#plots", view: () => fresh("array") },
  { title: "Down to nanoseconds", text: "A 20 µs igniter capture at one sample per nanosecond. The 6 ns spike still shows with the whole capture on screen.", target: "#plots", cursor: 11.2e-6, view: () => fresh("pulse") },
  { title: "Out to years", text: "Three years of seal leak rate. After the second new seal the leak grows much faster.", target: "#plots", view: () => fresh("history") },
  { title: "Hand it to a colleague", text: "Copy link sends exactly this view: data, plots, formulas and time range.", target: "#share", view: () => firing({ ...lined, t0: 2.6, t1: 4.6 }) },
];
