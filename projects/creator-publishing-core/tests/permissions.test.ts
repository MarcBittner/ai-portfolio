import { describe, expect, it } from "vitest";
import { AppError } from "../lib/errors";
import {
  can,
  canActOnPost,
  PERMISSIONS,
  permissionsFor,
  roleMatrix,
  assertCan,
} from "../lib/permissions";

describe("role permissions", () => {
  it("owner can do everything and the other roles narrow down", () => {
    expect(permissionsFor("owner")).toEqual([...PERMISSIONS]);
    expect(can("manager", "billing:view")).toBe(true);
    expect(can("manager", "billing:manage")).toBe(false);
    expect(can("creator", "post:schedule")).toBe(true);
    expect(can("creator", "post:publish")).toBe(false);
    expect(can("creator", "billing:view")).toBe(false);
    expect(can("viewer", "post:create")).toBe(false);
    expect(can("viewer", "notifications:manage_own")).toBe(true);
  });

  it("rejects unknown roles and names the missing permission", () => {
    expect(permissionsFor("intern")).toEqual([]);
    try {
      assertCan("creator", "billing:view");
      throw new Error("expected assertCan to throw");
    } catch (error) {
      expect(error).toBeInstanceOf(AppError);
      const app = error as AppError;
      expect(app.code).toBe("FORBIDDEN");
      expect(app.message).toContain("billing:view");
      expect(app.message).toContain("creator");
    }
  });

  it("creators only act on posts they authored", () => {
    expect(canActOnPost({ id: "m_cleo", role: "creator" }, { authorId: "m_cleo" }, "post:schedule")).toBe(true);
    expect(canActOnPost({ id: "m_cleo", role: "creator" }, { authorId: "m_ben" }, "post:schedule")).toBe(false);
    expect(canActOnPost({ id: "m_ben", role: "manager" }, { authorId: "m_cleo" }, "post:schedule")).toBe(true);
    expect(canActOnPost({ id: "m_dev", role: "viewer" }, { authorId: "m_dev" }, "post:schedule")).toBe(false);
  });

  it("publishes the same matrix to the UI", () => {
    const rows = roleMatrix();
    expect(rows.map((r) => r.role)).toEqual(["owner", "manager", "creator", "viewer"]);
    expect(rows[2].permissions).toEqual(permissionsFor("creator"));
  });
});
