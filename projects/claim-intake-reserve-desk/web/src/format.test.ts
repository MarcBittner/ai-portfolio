import { expect, test } from "vitest";
import { money, statusLabel } from "./format";

test("cents render as dollars", () => expect(money(1234567)).toBe("$12,345.67"));
test("statuses use claim desk words", () => expect(statusLabel("held")).toBe("Needs a person"));
