import { describe, expect, it } from "vitest";
import { carry, parseAddress } from "../src/shared/carry";
import { newItems, oldItems } from "../src/shared/items";
import type { OldApplication } from "../src/shared/model";
import { juniper, oldApp, person, quayside, signed } from "./fixtures";

const asked = (old: OldApplication, partner = juniper) => newItems(carry(old, partner).app, partner).map((item) => item.id);

describe("what is still open on the new form", () => {
  it("asks only for what the old API never held", () => {
    expect(asked(oldApp({ agreement: signed }))).toEqual(["control", "sign:OWNERSHIP_CERTIFICATE"]);
  });

  it("does not read a share of 0 as an answer", () => {
    const old = oldApp({ people: [person("a", { is_signer: true }), person("b", { ownership_percent: 0 })] });
    const { app, notes } = carry(old, juniper);
    expect(app.participants[1]!.ownership_bps).toBeUndefined();
    expect(asked(old)).toContain("share:b");
    expect(notes.find((note) => note.to === "participants[b].ownership_bps")!.how).toBe("asked");
  });

  it("asks for all shares when they add up to more than 100%", () => {
    const old = oldApp({ people: [person("a", { is_signer: true, ownership_percent: 60 }), person("b", { ownership_percent: 55 })] });
    expect(asked(old)).toContain("shares-total");
  });

  it("never picks the control person from a job title", () => {
    const old = oldApp({ people: [person("a", { is_signer: true, title: "Chief Executive Officer" })] });
    expect(carry(old, juniper).app.participants.some((each) => each.control_person)).toBe(false);
    expect(asked(old)).toContain("control");
  });

  it("works out the kind of LLC from its owners, and asks a corporation", () => {
    const one = (share: number) => oldApp({ people: [person("a", { is_signer: true, ownership_percent: share })] });
    expect(carry(oldApp(), juniper).app.structure).toBe("MULTI_MEMBER_LLC");
    expect(carry(one(100), juniper).app.structure).toBe("SOLE_MEMBER_LLC");
    expect(carry(one(60), juniper).app.structure).toBe("MULTI_MEMBER_LLC");
    // Unknown share: the answer to the share settles it, so it is not a second question.
    expect(carry(one(0), juniper).app.structure).toBe("STRUCTURE_UNSPECIFIED");
    expect(asked(one(0))).not.toContain("structure");
    expect(asked(oldApp({ entity_type: "CORPORATION" }))).toContain("structure");
  });

  it("checks owners from the partner's threshold up", () => {
    const people = [
      person("a", { is_signer: true, ownership_percent: 80 }),
      person("b", { ownership_percent: 12, check: null }),
    ];
    expect(asked(oldApp({ people }))).not.toContain("check:b");
    expect(asked(oldApp({ people }), quayside)).toContain("check:b");
  });
});

describe("which proofs still count", () => {
  it("drops an approval given for a name the person no longer has", () => {
    const renamed = person("a", { is_signer: true });
    renamed.full_name = "Person A-Married";
    expect(asked(oldApp({ people: [renamed, person("b")] }))).toContain("check:a");
    // The old API still calls it approved.
    expect(oldItems(oldApp({ people: [renamed, person("b")] })).map((item) => item.id)).toEqual(["sign:ACCOUNT_AGREEMENT"]);
  });

  it("keeps a check for exactly the partner's number of days", () => {
    const finished = (date: string) => {
      const each = person("a", { is_signer: true });
      each.check!.finished_on = date;
      return asked(oldApp({ people: [each, person("b")] }));
    };
    // 14 Oct 2026 to 12 Jan 2027 is 90 days.
    expect(finished("2026-10-14")).not.toContain("check:a");
    expect(finished("2026-10-13")).toContain("check:a");
  });

  it("keeps the reference of a check that is still running, so its answer finds the person", () => {
    const each = person("a", { is_signer: true });
    each.check = { ...each.check!, status: "PENDING", finished_on: "" };
    const old = oldApp({ people: [each, person("b")] });
    expect(carry(old, juniper).app.checks[0]).toMatchObject({ reference: "chk-a", status: "PENDING", participant_id: "a" });
    expect(asked(old)).toContain("wait:a");
    expect(asked(old)).not.toContain("check:a");
  });

  it("asks for the agreement again only when its wording or the company name changed", () => {
    expect(asked(oldApp({ agreement: signed }))).not.toContain("sign:ACCOUNT_AGREEMENT");
    expect(asked(oldApp({ agreement: signed }), quayside)).toContain("sign:ACCOUNT_AGREEMENT");
    expect(asked(oldApp({ agreement: signed, legal_name: "Other Co LLC" }))).toContain("sign:ACCOUNT_AGREEMENT");
  });
});

describe("the one-line address", () => {
  it("splits an address that can be read only one way", () => {
    expect(parseAddress("18 Canal Street, Suite 4, New York, NY 10013")).toEqual({
      line1: "18 Canal Street", line2: "Suite 4", city: "New York", state: "NY", zip: "10013",
    });
    expect(parseAddress("18 Canal Street, Albany, ny 12207-0001")?.state).toBe("NY");
  });

  it.each(["18 Canal Street Albany NY 12207", "PO Box 12, Albany, NY 12207", "18 Canal Street, Albany, ZZ 12207", "a, b, c, Albany, NY 12207", ""])(
    "asks instead of guessing: %s",
    (line) => {
      expect(parseAddress(line)).toBeNull();
      expect(asked(oldApp({ address: line }))).toContain("address");
    },
  );
});
