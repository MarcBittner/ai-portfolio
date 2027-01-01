import { describe, expect, it } from "vitest";
import { loadDb, type Db } from "../src/engine/data";
import { parse, printQuery, QueryError } from "../src/engine/lang";
import { compile, membership } from "../src/engine/evaluate";

const base = {
  employees: `id,name,title,department,status,work_state,start_date,end_date,manager_since,manager_id
A,Ann,Boss,X,ACTIVE,CA,2020-01-01,,2024-01-01,
B,Bob,Dev,X,ACTIVE,,2021-01-01,,,A
C,Cy,Dev,Y,LEAVE,NY,2022-01-01,,,A
D,Di,Dev,Y,ACTIVE,CA,2025-12-01,,,B`,
  trainings: `id,employee_id,course,assigned_on,completed_on
T1,A,Alpha,2024-01-01,2024-02-01
T2,A,Beta,2024-01-01,
T3,B,Beta,2024-01-01,`,
  devices: `id,employee_id,kind,serial,returned_on
V1,C,Laptop,S1,`,
  changes: "date,table,id,field,value",
};
const db: Db = loadDb(base).db!;
const run = (where: string) => {
  const q = compile(parse(`SELECT name FROM employees WHERE ${where}`), db);
  const s = db.asOf("2026-01-01");
  return [...s.employees.values()].filter((e) => membership(q, s, e).listed).map((e) => e.id).join("");
};
const view = (where: string, id: string) => {
  const s = db.asOf("2026-01-01");
  return membership(compile(parse(`SELECT name FROM employees WHERE ${where}`), db), s, s.employees.get(id)!);
};
const fails = (text: string) => {
  try {
    compile(parse(text), db);
  } catch (e) {
    if (e instanceof QueryError) return e.message;
    throw e;
  }
  return "no error";
};

describe("SQL truth with blanks", () => {
  it("leaves a blank out of both a comparison and its opposite", () => {
    expect(run("work_state = 'CA'")).toBe("AD");
    expect(run("work_state != 'CA'")).toBe("C");
    expect(run("NOT work_state = 'CA'")).toBe("C");
    expect(run("work_state NOT IN ('CA')")).toBe("C");
    expect(run("work_state IS NULL")).toBe("B");
  });
  it("keeps AND before OR, and honours brackets", () => {
    expect(run("status = 'LEAVE' OR status = 'ACTIVE' AND work_state = 'CA'")).toBe("ACD");
    expect(run("(status = 'LEAVE' OR status = 'ACTIVE') AND work_state = 'CA'")).toBe("AD");
  });
  it("does dates, both ways round", () => {
    expect(run("start_date >= TODAY - 31")).toBe("D"); // 31 days before 1 January is 1 December
    expect(run("start_date > TODAY - 31")).toBe("");
    expect(run("TODAY - start_date = 31")).toBe("D");
    expect(run("start_date BETWEEN '2021-01-01' AND '2022-01-01'")).toBe("BC");
  });
  it("matches LIKE patterns", () => {
    expect(run("name LIKE '%n%'")).toBe("A");
    expect(run("name LIKE 'B_b'")).toBe("B");
    expect(run("name NOT LIKE '%i'")).toBe("ABC");
  });
  it("walks to the manager", () => {
    expect(run("manager.name = 'Ann'")).toBe("BC");
    expect(run("manager.manager.name = 'Ann'")).toBe("D");
    expect(run("manager IS NULL")).toBe("A");
  });
});

describe("one-to-many relations", () => {
  it("returns a person once per matching record when a relation is joined", () => {
    expect(view("trainings.course LIKE '%a'", "A").rows).toBe(2);
    expect(view("EXISTS(trainings WHERE course LIKE '%a')", "A").rows).toBe(1);
  });
  it("gives a person without records one empty row, so IS NULL is true for them", () => {
    expect(run("trainings.completed_on IS NULL")).toBe("ABCD");
    expect(run("EXISTS(trainings WHERE completed_on IS NULL)")).toBe("AB");
  });
  it("counts records", () => {
    expect(run("COUNT(trainings) = 0")).toBe("CD");
    expect(run("COUNT(trainings WHERE course = 'Beta') >= 1")).toBe("AB");
    expect(run("COUNT(reports WHERE status = 'ACTIVE') = 1")).toBe("AB");
  });
});

describe("cannot tell", () => {
  it("is raised when a blank value decides the answer", () => {
    expect(view("work_state = 'CA'", "B").unsure).toBe(true);
    expect(view("work_state = 'CA' AND status = 'LEAVE'", "B").unsure).toBe(false);
    expect(view("work_state = 'CA' OR status = 'ACTIVE'", "B").unsure).toBe(false);
    expect(view("COALESCE(work_state, 'CA') = 'CA'", "B").unsure).toBe(false);
  });
  it("sees a blank inside EXISTS, and through NOT EXISTS, where SQL hides it", () => {
    expect(view("EXISTS(reports WHERE work_state = 'TX')", "A")).toMatchObject({ listed: false, unsure: true });
    expect(view("NOT EXISTS(reports WHERE work_state = 'TX')", "A")).toMatchObject({ listed: true, unsure: true });
    expect(view("EXISTS(reports WHERE work_state = 'NY')", "A")).toMatchObject({ listed: true, unsure: false });
  });
  it("does not call a missing record a blank value", () => {
    expect(view("devices.kind = 'Laptop'", "A").unsure).toBe(false);
  });
});

describe("errors a person can act on", () => {
  it("names the nearest field", () => expect(fails("SELECT name FROM employees WHERE work_sate = 'CA'")).toContain("Did you mean work_state"));
  it("refuses mixed types", () => expect(fails("SELECT name FROM employees WHERE start_date < 5")).toContain("date"));
  it("refuses an impossible date", () => expect(fails("SELECT name FROM employees WHERE start_date < '2026-02-30'")).toContain("2026-02-30"));
  it("explains double quotes", () => expect(fails('SELECT name FROM employees WHERE status = "ACTIVE"')).toContain("single quotes"));
  it("refuses other statements", () => expect(fails("DELETE FROM employees")).toContain("SELECT"));
  it("needs a WHERE", () => expect(fails("SELECT name FROM employees")).toContain("WHERE"));
  it("stops at deep nesting", () => expect(fails("SELECT name FROM employees WHERE " + "(".repeat(3000))).toMatch(/nested|long/));
  it("says LIMIT is not supported", () => expect(fails("SELECT name FROM employees WHERE status = 'A' LIMIT 5")).toContain("LIMIT"));
  it("refuses a bare list compared with a value", () => expect(fails("SELECT name FROM employees WHERE reports = 'x'")).toContain("EXISTS"));
});

it("prints a query that parses to the same query", () => {
  const text = `select name, manager.name from employees where not (status = 'LEAVE' or work_state in ('CA','NY'))
    and exists(reports where status = 'ACTIVE' and name like 'O''%') and coalesce(manager_since, start_date) <= today - 180 and count(trainings) > 0`;
  const once = printQuery(parse(text));
  expect(printQuery(parse(once))).toBe(once);
  expect(once).toContain("'O''%'");
});
