import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { CATALOGUE, ROOMS, type Room } from "../web/data";
import { check, type Piece, type Report } from "../web/check";

const RUNS = 4, TRIES = 3;

const prompt = (room: Room) => `You are the interior designer in a furniture shop. Choose pieces from the catalogue and place them in the customer's room.

Customer's wish: "${room.wish}"
Budget: ${room.budget} US dollars in total.

Room, in inches: width ${room.w} (x from 0 at the left wall to ${room.w} at the right wall), depth ${room.d} (z from 0 at the back wall to ${room.d} at the front wall).
Door: on the ${room.door.wall} wall, from ${room.door.at} to ${room.door.at + room.door.width} along it, hinge at the ${room.door.hinge} end, opens into the room.
Window: on the ${room.window.wall} wall, from ${room.window.at} to ${room.window.at + room.window.width} along it, sill ${room.window.sill} in high.

Each piece: x,z is the centre of its footprint. rot is 0, 90, 180 or 270 and says where its front faces: 0 toward the front wall, 90 toward the right wall, 180 toward the back wall, 270 toward the left wall. Catalogue w is the width across the front, d is the depth; at rot 90 or 270, w lies along z and d along x.

Rules, all checked by a program:
1. Five or six pieces, including: ${room.needs.join(", ")}.
2. Every piece fully inside the room, no two overlapping.
3. Nothing inside the quarter circle the door sweeps.
4. A square of 36 by 36 inches must be able to travel from just inside the door to touch every sofa, armchair, bed, chair, bookcase and dresser.
5. Nothing taller than the window sill within 8 in of the window.
6. Total price within the budget.

Catalogue:
${JSON.stringify(CATALOGUE.map(({ colour, ...i }) => i))}

Answer with one JSON object and nothing else: {"pieces":[{"sku":"...","x":0,"z":0,"rot":0}]}`;

const retry = (room: Room, pieces: Piece[], r: Report) => `${prompt(room)}

Your previous answer was:
${JSON.stringify({ pieces })}

The program's checks failed:
${r.checks.filter((c) => !c.ok).map((c) => "- " + c.detail).join("\n")}

Send a corrected answer in the same form.`;

mkdirSync("record/calls", { recursive: true });
const runs: { room: string; n: number; tries: Piece[][] }[] = [];
for (const room of ROOMS) {
  for (let n = 1; n <= RUNS; n++) {
    const tries: Piece[][] = [];
    let text = prompt(room);
    for (let t = 1; t <= TRIES; t++) {
      const out = execFileSync("claude", ["-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""],
        { input: text, encoding: "utf8", timeout: 300_000 });
      writeFileSync(`record/calls/${room.id}-run${n}-try${t}.prompt.txt`, text);
      writeFileSync(`record/calls/${room.id}-run${n}-try${t}.answer.txt`, out);
      const pieces = (JSON.parse(out.slice(out.indexOf("{"), out.lastIndexOf("}") + 1)).pieces as Piece[])
        .map((p) => ({ sku: String(p.sku), x: Number(p.x), z: Number(p.z), rot: Number(p.rot) }));
      tries.push(pieces);
      const r = check(room, pieces);
      console.log(room.id, n, t, r.ok ? "passed" : r.checks.filter((c) => !c.ok).map((c) => c.id).join(","));
      if (r.ok) break;
      text = retry(room, pieces, r);
    }
    runs.push({ room: room.id, n, tries });
    writeFileSync("web/recorded.json", JSON.stringify({ model: "Claude Sonnet", made: "2026-12-31", runs }) + "\n");
  }
}
