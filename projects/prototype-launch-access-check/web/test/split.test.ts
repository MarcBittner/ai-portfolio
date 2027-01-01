import { expect, it } from "vitest";
import { splitSql } from "../src/engine/split";
import { readable } from "../src/ui/order";

it("does not cut inside quotes, dollar quotes or comments, and keeps line numbers", () => {
  const sql = `\\restrict abc
-- a; b
create table a (x text default 'it''s; fine');
/* one; /* two; */ three; */
create function f() returns void language plpgsql as $body$ begin perform 1; end; $body$;

insert into a values (E'x\\'; y'), ('$1;$2');select "odd;name" from a`;
  expect(splitSql(sql).map((s) => [s.line, s.text.slice(0, 15)])).toEqual([
    [3, "create table a "], [5, "create function"], [7, "insert into a v"], [7, 'select "odd;nam'],
  ]);
});

it("survives text that never closes", () => {
  expect(splitSql("select 'abc").length).toBe(1);
  expect(splitSql("select $x$ abc").length).toBe(1);
  expect(splitSql("  ;; \n-- only a comment")).toEqual([]);
});

it("shows names before ids, so a phone shows what leaked", () => {
  const id = "b0000000-0000-4000-8000-000000000001";
  expect(readable([{ id, class_id: null, first_name: "Ines" }, { id, class_id: id, first_name: "Dao" }])).toEqual(["first_name", "id", "class_id"]);
});
