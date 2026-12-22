import type { Comic } from "./model";

export const SAMPLE: Comic = {
  title: "High Score at Sunset",
  panels: [
    { id: "p1", shot: "wide", setting: "rooftop at dusk", cast: [{ who: "mika", mood: "calm" }, { who: "ren", mood: "calm" }],
      lines: [{ who: "mika", kind: "speech", text: "The cabinet closes at midnight." }] },
    { id: "p2", shot: "medium", setting: "arcade", cast: [{ who: "ren", mood: "shocked" }],
      lines: [{ who: "ren", kind: "shout", text: "Someone beat your score!" }] },
    { id: "p3", shot: "close", setting: "arcade", cast: [{ who: "mika", mood: "angry" }],
      lines: [{ who: "mika", kind: "thought", text: "Only one player knows that combo." }] },
  ],
};
