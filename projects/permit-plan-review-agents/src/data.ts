import { Door, Revision, Room } from "./types";

const rooms = (restTurn: number, corrH: number): Room[] => [
  { id: "R1", name: "Lobby", x: 0, y: 0, w: 18, h: 15, use: "business" },
  { id: "R2", name: "Storage", x: 18, y: 0, w: 14, h: 15, use: "storage" },
  { id: "R3", name: "Restroom", x: 32, y: 0, w: 12, h: 15, use: "restroom", turningIn: restTurn },
  { id: "R4", name: "Workshop", x: 44, y: 0, w: 16, h: 15, use: "industrial" },
  { id: "C1", name: "Corridor", x: 0, y: 15, w: 60, h: corrH, use: "corridor" },
  { id: "R5", name: "Open office", x: 0, y: 19, w: 35, h: 21, use: "business" },
  { id: "R6", name: "Training room", x: 35, y: 19, w: 25, h: 21, use: "assembly" },
];

const baseDoors = (restDoor: number): Door[] => [
  { id: "D1", a: "R1", b: "outside", x: 9, y: 0, clearIn: 36 },
  { id: "D2", a: "R1", b: "C1", x: 9, y: 15, clearIn: 34 },
  { id: "D3", a: "R2", b: "C1", x: 25, y: 15, clearIn: 32 },
  { id: "D4", a: "R3", b: "C1", x: 38, y: 15, clearIn: restDoor },
  { id: "D5", a: "R4", b: "C1", x: 52, y: 15, clearIn: 36 },
  { id: "D7", a: "R5", b: "C1", x: 15, y: 19, clearIn: 36 },
  { id: "D8", a: "R6", b: "C1", x: 47, y: 19, clearIn: 36 },
];

export const REVISIONS: Revision[] = [
  {
    id: "A", label: "Rev A: first submission", lot: { x: 0, y: 0, w: 80, h: 120 },
    building: { x: 3.5, y: 18, w: 60, h: 40 }, heightFt: 32,
    rooms: rooms(54, 3.5), doors: baseDoors(30), ramps: [{ id: "Entrance ramp", riseIn: 30, runFt: 20 }],
  },
  {
    id: "B", label: "Rev B: resubmission after comments", lot: { x: 0, y: 0, w: 80, h: 120 },
    building: { x: 6, y: 22, w: 60, h: 40 }, heightFt: 36.5,
    rooms: rooms(60, 4), doors: [...baseDoors(30), { id: "D9", a: "R6", b: "outside", x: 60, y: 30, clearIn: 36 }],
    ramps: [{ id: "Entrance ramp", riseIn: 30, runFt: 29.5 }],
  },
];

export const STORY = {
  A: "A one-story office and workshop on an 80 by 120 ft lot. Reviewers would find setbacks, a narrow corridor, a restroom that is too small, a training room that reaches only one exit and a steep ramp.",
  B: "The designer moved the building, widened the corridor, enlarged the restroom and added a second exit. The resubmission also raised the roof by 4.5 ft, left one door alone and lengthened the ramp until its slope is within measuring tolerance of the limit.",
} as const;
