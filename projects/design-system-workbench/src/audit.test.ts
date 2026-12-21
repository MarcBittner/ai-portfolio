import { canPublish, runAudit } from "./audit";
import { THEMES } from "./tokens";

const spec = { iconOnlyButtonLabel: "Add device", fieldLabel: "Name" };

describe("accessibility gate", () => {
  it("passes the shipped light and dark themes", () => {
    expect(canPublish(runAudit(THEMES.light, spec))).toBe(true);
    expect(canPublish(runAudit(THEMES.dark, spec))).toBe(true);
  });
  it("blocks the off-brand palette on contrast", () => {
    const failed = runAudit(THEMES["off-brand"], spec).filter((c) => !c.pass).map((c) => c.id);
    expect(failed).toEqual(expect.arrayContaining(["muted", "button", "border"]));
  });
  it("blocks an icon-only button with no name", () => {
    const checks = runAudit(THEMES.light, { ...spec, iconOnlyButtonLabel: " " });
    expect(checks.find((c) => c.id === "icon-name")?.pass).toBe(false);
  });
});
