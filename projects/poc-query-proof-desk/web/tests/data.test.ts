import { expect, it } from "vitest";
import { loadDb } from "../src/engine/data";
import { SAMPLE_CSVS } from "../src/engine/samples";

const withEmployees = (employees: string) => loadDb({ ...SAMPLE_CSVS, employees });

it("loads the sample without a notice", () => {
  const r = loadDb(SAMPLE_CSVS);
  expect(r.errors).toEqual([]);
  expect(r.notices).toEqual([]);
  expect(r.db!.asOf("2026-03-08").trainings.get("T02")!.fields.completed_on).toBeNull();
  expect(r.db!.asOf("2026-03-09").trainings.get("T02")!.fields.completed_on).toBe("2026-03-09");
});

it("takes a reader's own table with quotes, a byte mark and new columns", () => {
  const r = withEmployees('\ufeffid,name,status,seat_cost,probation_ends\r\n1,"Lee, Jo",ACTIVE,12.5,2026-04-01\r\n2,"Say ""hi""",ACTIVE,,\r\n');
  expect(r.errors).toEqual([]);
  const e = r.db!.asOf("2026-03-02").employees;
  expect(e.get("1")!.fields).toMatchObject({ name: "Lee, Jo", seat_cost: 12.5, probation_ends: "2026-04-01" });
  expect(e.get("2")!.fields.name).toBe('Say "hi"');
  expect(r.db!.schema.employees).toMatchObject({ seat_cost: "number", probation_ends: "date", start_date: "date" });
  expect(r.notices.join(" ")).toContain("not in the employees table");
});

it("names the row and the column that is wrong", () => {
  expect(withEmployees("id,name,status,start_date\n1,Jo,ACTIVE,03/04/2026").errors[0]).toMatch(/row 2.*start_date.*YYYY-MM-DD/i);
  expect(withEmployees("id,name,status\n1,Jo,ACTIVE\n1,Al,ACTIVE").errors[0]).toMatch(/row 3.*1/);
  expect(withEmployees("name,status\nJo,ACTIVE").errors[0]).toMatch(/id/);
  expect(withEmployees("").errors[0]).toMatch(/empty/);
  expect(withEmployees("id,name,status\n1,Jo").errors[0]).toMatch(/row 2/);
  expect(withEmployees("id,name,__proto__\n1,Jo,x").errors[0]).toMatch(/column/);
});

it("refuses a table that is too large for the page", () => {
  const rows = Array.from({ length: 1001 }, (_, i) => `${i},P${i},ACTIVE`).join("\n");
  expect(withEmployees("id,name,status\n" + rows).errors[0]).toContain("1,000");
});
