import type { Db } from "./db";

type Row = [page: number, line: number, speaker: string, body: string];

const OKAFOR: Row[] = [
  [14, 1, "Q", "Where were you when the truck arrived at the yard?"],
  [14, 2, "A", "I was at the loading desk, finishing the manifest."],
  [14, 3, "Q", "What time did it arrive?"],
  [14, 4, "A", "About 4:30 in the afternoon, I think."],
  [14, 5, "Q", "Did you inspect the load before you signed for it?"],
  [14, 6, "A", "No, I did not inspect it. I signed because the driver was in a hurry."],
  [14, 7, "Q", "Who else was present?"],
  [14, 8, "A", "Dana Whitfield from dispatch and a driver, Mr. Pruitt."],
  [15, 1, "Q", "And you recieved the bill of lading at that time?"],
  [15, 2, "A", "Yes, the driver handed me the paperwork directly."],
  [15, 3, "Q", "How many pallets were on the trailer?"],
  [15, 4, "A", "There were 14 pallets, all strapped down."],
];

const LINDQVIST: Row[] = [
  [31, 1, "Q", "Did you review the maintenance log before the inspection?"],
  [31, 2, "A", "Yes, I reviewed it the night before."],
  [31, 3, "Q", "Was the brake service recorded in it?"],
  [31, 4, "A", "It was recorded on March 3rd."],
];

export async function seed(db: Db): Promise<void> {
  await db.exec(`
    insert into transcripts values
      ('okafor', 'Harlan v. Brightwater Freight', 'M. Okafor', current_date + 9, null),
      ('lindqvist', 'Harlan v. Brightwater Freight', 'R. Lindqvist', current_date - 3, null)`);
  for (const [id, rows] of [["okafor", OKAFOR], ["lindqvist", LINDQVIST]] as const) {
    for (const [page, line, speaker, body] of rows) {
      await db.query("insert into lines values ($1,$2,$3,$4,$5)", [id, page, line, speaker, body]);
    }
  }
}
