import { describe, expect, it } from "vitest";
import { addMonths, BRIEF, judge, wholeMonths, type Brief, type Measured, type Photo, type PhotoSet } from "./rules";

// Every expected value below was worked out on paper from the brief, not copied from the program.
const DAY = "2026-12-29";
let h = 1;
const hash = () => Array.from({ length: 8 }, () => (h = (h * 48271) % 2147483647).toString(16).padStart(8, "0")).join("");
const good = (m: Partial<Measured> = {}): Measured => ({
  width: 720, height: 960, camera: null, faces: 1, yaw: 0, pitch: 0, faceShare: 0.5, sharp: 200, light: 180, glare: 0, hash: hash(), ...m,
});
let no = 0;
const ph = (tray: Photo["tray"], m: Partial<Measured>, more: Partial<Photo> = {}): Photo =>
  ({ no: ++no, tray, file: `DSC_${no}.jpg`, m: good(m), ...more });
const today = (m: Partial<Measured> = {}) => ph("recent", { camera: `${DAY}T10:00:00`, ...m });
const turned = (asked: Photo["asked"], yaw: number, pitch: number) =>
  ph("pose", { camera: `${DAY}T10:05:00`, yaw, pitch }, { asked });
const old = (camera: string | null, typed?: string, file?: string) =>
  ph("old", { camera: camera && `${camera}T12:00:00` }, { typed, ...(file ? { file } : {}) });
const set = (photos: Photo[], birth = "1990-04-02"): PhotoSet =>
  ({ id: "T", birth, sent: `${DAY}T12:00:00+00:00`, lang: "en", photos });
const front = () => [today(), today()];
const poses = () => [turned("left", 25, 0), turned("right", -25, 0)];
const brief = (b: Partial<Brief> = {}): Brief => ({ ...BRIEF, ...b });

describe("days", () => {
  it("adds months without running over the end of a month", () => {
    expect(addMonths("2024-02-29", 12)).toBe("2025-02-28");
    expect(addMonths("2026-12-29", -120)).toBe("2016-12-29");
    expect(addMonths("2025-08-31", 6)).toBe("2026-02-28");
  });
  it("counts whole months", () => {
    expect(wholeMonths("2025-02-14", "2025-11-13")).toBe(8);
    expect(wholeMonths("2025-02-14", "2025-11-14")).toBe(9);
  });
});

describe("a complete set is paid", () => {
  it("pays 7 photos at 0.50 plus 40%: 4.90", () => {
    const v = judge(set([...front(), ...poses(), old("2019-05-01"), old("2022-05-01"), old("2025-05-01")]), brief());
    expect(v.state).toBe("pay");
    expect(v.kept).toHaveLength(7);
    expect(v.cents).toBe(490);
  });
  it("pays at most 4 + 4 + 16 = 24 photos: 12.00, with the bonus 16.80", () => {
    const four = [today(), today(), today(), today(), today()];
    const p = [turned("left", 25, 0), turned("right", -25, 0), turned("up", 0, 25), turned("down", 0, -25), turned("left", 30, 0)];
    const many = Array.from({ length: 18 }, (_, i) => old(`${2017 + (i % 9)}-0${1 + (i % 9)}-1${i % 9}`));
    const s = set([...four, ...p, ...many]);
    expect(judge(s, brief()).cents).toBe(1680);
    expect(judge(s, brief({ deadline: "2026-12-01" })).cents).toBe(1200);
  });
  it("is not sent back for a blurred photo it does not need", () => {
    const v = judge(set([...front(), ...poses(), old("2019-05-01"), old("2022-05-01"), old("2025-05-01"),
      ph("old", { camera: "2021-01-01T10:00:00", sharp: 1 })]), brief());
    expect(v.state).toBe("pay");
    expect(v.asks).toHaveLength(0);
    expect(v.out.map((o) => o.faults[0].code)).toEqual(["blurred"]);
  });
  it("loses the bonus at the deadline itself, in UTC", () => {
    const base = set([...front(), ...poses(), old("2019-05-01"), old("2022-05-01"), old("2025-05-01")]);
    const at = (sent: string) => judge({ ...base, sent }, brief({ deadline: "2026-12-29" }));
    expect(at("2026-12-29T00:59:59+01:00").bonus).toBe(true);
    expect(at("2026-12-29T01:00:00+01:00").bonus).toBe(false);
  });
});

describe("what a date proves", () => {
  it("does not believe a typed date alone", () => {
    const v = judge(set([...front(), ...poses(), old(null, "2018-06-01"), old("2026-02-01"), old("2026-05-01"), old("2026-10-01")]), brief());
    expect(v.state).toBe("ask");
    expect(v.asks).toHaveLength(1);
    expect(v.asks[0]).toMatchObject({ kind: "original", no: v.out[0].photo.no });
    // Oldest proven 2026-02-01, newest 2026-10-01: an older one must be from 2025-10-01 or before.
    expect(v.asks[0].before).toBe("2025-10-01");
  });
  it("lets a chat copy prove the gap as the OLDER photo, by the day it was received", () => {
    const copy = old(null, "2018-06-01", "IMG-20200310-WA0004.jpg");
    const v = judge(set([...front(), ...poses(), copy, old("2021-03-09"), old("2021-03-10")]), brief());
    expect(v.state).toBe("pay");
    expect(v.gap).toMatchObject({ from: "2020-03-10", to: "2021-03-10" });
  });
  it("and one day less is not a year", () => {
    const copy = old(null, "2018-06-01", "IMG-20200310-WA0004.jpg");
    expect(judge(set([...front(), ...poses(), copy, old("2021-03-08"), old("2021-03-09")]), brief()).state).toBe("ask");
  });
  it("never uses a chat copy as the NEWER photo: it may be much older than the day it was received", () => {
    const copy = old(null, "2025-06-01", "IMG-20250610-WA0004.jpg");
    const v = judge(set([...front(), ...poses(), copy, old("2019-03-09"), old("2019-05-09")]), brief());
    expect(v.state).toBe("ask");
    expect(v.asks).toHaveLength(1);
  });
  it("leaves chat copies out when the brief refuses them, and asks for the originals", () => {
    const s = set([...front(), ...poses(), old(null, "2018-06-01", "IMG-20200310-WA0004.jpg"), old("2021-03-09"), old("2022-03-10")]);
    expect(judge(s, brief()).state).toBe("pay");
    expect(judge(s, brief({ chatCopies: false })).asks).toMatchObject([{ kind: "original", no: s.photos[4].no }]);
  });
  it("refuses a chat copy with a typed date after the day it was received", () => {
    const v = judge(set([...front(), ...poses(), old(null, "2021-06-01", "IMG-20200310-WA0004.jpg"), old("2021-03-09"), old("2022-03-10")]), brief());
    expect(v.out[0].faults[0].code).toBe("typed-after-copy");
  });
  it("sees a picture of an old print: the camera day is much later than the typed day", () => {
    const v = judge(set([...front(), ...poses(), old(DAY, "2017-07-01"), old("2024-03-09"), old("2025-06-10")]), brief());
    expect(v.out[0].faults[0].code).toBe("print");
  });
  it("corrects the typed date for free when the camera day is earlier", () => {
    const v = judge(set([...front(), ...poses(), old("2018-07-01", "2021-07-01"), old("2024-03-09"), old("2025-06-10")]), brief());
    expect(v.state).toBe("pay");
    expect(v.fixes).toMatchObject([{ code: "date", to: "2018-07-01" }]);
  });
  it("does not delete a photo for a typing mistake: a day before the birth is no date", () => {
    const v = judge(set([...front(), ...poses(), old(null, "0219-08-17"), old("2022-03-09"), old("2024-03-09"), old("2025-06-10")]), brief());
    expect(v.erase).toHaveLength(0);
    expect(v.out[0].faults[0].code).toBe("no-date");
  });
  it("refuses a camera day in the future", () => {
    const v = judge(set([...front(), ...poses(), old("2031-07-01"), old("2024-03-09"), old("2025-06-10")]), brief());
    expect(v.out[0].faults[0].code).toBe("future");
  });
});

describe("the window of old photos", () => {
  it("is ten years, both ends checked", () => {
    const s = (d: string) => judge(set([...front(), ...poses(), old(d), old("2022-05-01"), old("2025-05-01")]), brief());
    expect(s("2016-12-29").state).toBe("pay");
    expect(s("2016-12-28").out[0].faults[0].code).toBe("too-old");
  });
  it("starts at the 18th birthday when that is later, and such photos must be deleted", () => {
    const v = judge(set([...front(), ...poses(), old("2022-09-01"), old("2023-09-09"), old("2024-09-10"), old("2026-09-10")], "2005-09-10"), brief());
    expect(v.state).toBe("ask"); // 2023-09-09 is one day before the birthday
    expect(v.erase).toHaveLength(2);
  });
  it("closes a set that cannot be completed, and says from when it can", () => {
    // 18 on 2026-05-10. Old photos must be from 2026-05-10 to 2026-12-28: no year fits.
    const v = judge(set([...front(), ...poses(), old("2026-06-01"), old("2026-08-01"), old("2026-10-01")], "2008-05-10"), brief());
    expect(v.state).toBe("close");
    expect(v.asks).toHaveLength(0);
    expect(v.openFrom).toBe("2027-05-11");
  });
  it("turns away a contributor who is not 18 yet", () => {
    const v = judge(set([...front()], "2009-01-01"), brief());
    expect(v.state).toBe("close");
    expect(v.minor).toBe(true);
  });
  it("does not take a chat copy when the person turned 18 inside the ten years", () => {
    const s = set([...front(), ...poses(), old(null, "2024-06-01", "IMG-20240610-WA0004.jpg"), old("2025-03-09"), old("2025-07-10")], "2005-01-01");
    expect(judge(s, brief()).out[0].faults[0].code).toBe("copy-age");
  });
});

describe("head turns", () => {
  const olds = () => [old("2019-05-01"), old("2022-05-01"), old("2025-05-01")];
  it("swaps left and right for free when the phone saved a mirrored picture", () => {
    const v = judge(set([...front(), turned("left", -25, 0), turned("right", 26, 0), ...olds()]), brief());
    expect(v.state).toBe("pay");
    expect(v.fixes.map((f) => f.code)).toEqual(["direction", "direction"]);
  });
  it("counts two turns to the same side once, and asks for another direction", () => {
    const v = judge(set([...front(), turned("left", 25, 0), turned("right", 33, 0), ...olds()]), brief());
    expect(v.asks).toMatchObject([{ kind: "turn", dirs: ["right", "up", "down"] }]);
    expect(v.out[0].faults[0].code).toBe("same-turn");
  });
  it("uses a photo turned two ways where it is needed", () => {
    const v = judge(set([...front(), turned("left", 25, 20), turned("left", 30, 0), ...olds()]), brief());
    expect(v.state).toBe("pay");
    expect(v.kept.filter((k) => k.role === "pose").map((k) => k.dir).sort()).toEqual(["left", "up"]);
  });
  it("does not count a turn that is too small", () => {
    const v = judge(set([...front(), turned("left", 25, 0), turned("right", -8, 0), ...olds()]), brief());
    expect(v.out[0].faults[0]).toMatchObject({ code: "small-turn", n: 8 });
  });
});

describe("moving a photo is cheaper than asking for one", () => {
  it("uses last month's selfie as an old photo", () => {
    const late = ph("recent", { camera: "2026-11-20T10:00:00" });
    const v = judge(set([...front(), late, ...poses(), old("2019-05-01"), old("2022-05-01")]), brief());
    expect(v.state).toBe("pay");
    expect(v.fixes).toMatchObject([{ code: "tray", to: "old" }]);
  });
  it("asks for a selfie of today when the camera date is from another day", () => {
    const v = judge(set([today(), ph("recent", { camera: null }), ...poses(), old("2019-05-01"), old("2022-05-01"), old("2025-05-01")]), brief());
    expect(v.asks).toMatchObject([{ kind: "selfie" }]);
    expect(v.out[0].faults[0].code).toBe("no-camera-day");
  });
});

describe("the day a selfie was taken", () => {
  const rest = () => [...poses(), old("2019-05-01"), old("2022-05-01"), old("2025-05-01")];
  const at = (sent: string, a: string, b: string) => {
    const r = rest();
    r[0].m.camera = r[1].m.camera = sent.slice(0, 19);
    return judge({ ...set([today({ camera: a }), today({ camera: b }), ...r]), sent }, brief());
  };
  it("is the contributor's day, although it is still yesterday in UTC", () => {
    expect(at("2026-12-30T01:20:00+13:00", "2026-12-30T01:10:00", "2026-12-30T01:11:00").state).toBe("pay");
  });
  it("may end before midnight when the set is sent just after", () => {
    expect(at("2026-12-30T00:04:00+01:00", "2026-12-29T23:57:00", "2026-12-29T23:58:00").state).toBe("pay");
    expect(at("2026-12-30T12:00:00+01:00", "2026-12-29T23:57:00", "2026-12-29T23:58:00").state).toBe("ask");
  });
});

describe("the same picture twice", () => {
  it("counts once and keeps the one with the better date", () => {
    const same = hash();
    const copy = old(null, "2019-05-01", "IMG-20210310-WA0004.jpg");
    copy.m.hash = same;
    const orig = old("2019-05-02");
    orig.m.hash = same;
    const v = judge(set([...front(), ...poses(), copy, orig, old("2022-05-01")]), brief());
    expect(v.out[0].photo.no).toBe(copy.no);
    expect(v.out[0].faults[0]).toMatchObject({ code: "same-picture", no: orig.no });
    expect(v.asks).toHaveLength(1);
  });
});

describe("two shots that look alike", () => {
  const pair = (a: string | null, b: string | null, tray: Photo["tray"] = "recent") => {
    const same = hash(), two = [a, b].map((camera) => ph(tray, { camera, hash: same }));
    return judge(set([...two, ...poses(), old("2019-05-01"), old("2022-05-01"), old("2025-05-01")]), brief());
  };
  it("are two photos when the camera took both that day at different times", () => {
    expect(pair(`${DAY}T10:00:00`, `${DAY}T10:00:09`).state).toBe("pay");
  });
  it("are one file sent twice when the camera time is the same", () => {
    expect(pair(`${DAY}T10:00:00`, `${DAY}T10:00:00`).asks).toMatchObject([{ kind: "selfie" }]);
  });
  it("are one picture when the files carry different days: nobody looks the same to the pixel a year later", () => {
    expect(pair("2020-01-01T10:00:00", "2021-06-01T10:00:00", "old").out.map((o) => o.faults[0].code)).toContain("same-picture");
  });
});

describe("the reviewer and the machine", () => {
  it("solves the set again without a photo the reviewer took out", () => {
    const s = set([...front(), ...poses(), old("2019-05-01"), old("2024-08-01"), old("2025-05-01")]);
    expect(judge(s, brief()).state).toBe("pay");
    s.photos[4].out = true;
    const v = judge(s, brief());
    expect(v.asks).toMatchObject([{ kind: "old", before: "2024-05-01" }]);
  });
  it("gives no verdict while a face was not measured", () => {
    const s = set([...front(), ...poses(), old("2019-05-01"), old("2024-08-01"), old("2025-05-01")]);
    s.photos[0].m.faces = null;
    expect(judge(s, brief()).state).toBe("wait");
  });
  it("asks for everything in an empty set, and for a year between the old ones", () => {
    const v = judge(set([]), brief());
    expect(v.asks.map((a) => a.kind)).toEqual(["selfie", "selfie", "turn", "turn", "old", "old", "old"]);
    expect(v.asks.some((a) => a.apart)).toBe(true);
  });
});

describe("the list of requests is enough and is the shortest", () => {
  // 400 random sets. Answering every request completes the set; no smaller number of new photos can.
  let seed = 7;
  const rnd = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
  const day = (from: string, days: number) => new Date(Date.parse(from) + days * 864e5).toISOString().slice(0, 10);
  const answer = (s: PhotoSet, b: Brief): PhotoSet => {
    const v = judge(s, b);
    const first = v.window.from, last = v.window.to;
    let n = 0;
    const extra = v.asks.map((a): Photo => {
      if (a.kind === "selfie") return today();
      if (a.kind === "turn") {
        const d = a.dirs![n++ % a.dirs!.length];
        return turned(d, d === "left" ? 30 : d === "right" ? -30 : 0, d === "up" ? 30 : d === "down" ? -30 : 0);
      }
      if (a.kind === "original") {
        const p = s.photos.find((x) => x.no === a.no)!;
        return old(p.typed!);
      }
      if (a.before && a.before >= first) return old(day(first, rnd(1 + (Date.parse(a.before) - Date.parse(first)) / 864e5)));
      if (a.after) return old(a.after);
      return old(a.apart ? (n++ % 2 ? last : first) : day(first, rnd(1 + (Date.parse(last) - Date.parse(first)) / 864e5)));
    });
    const replaced = new Set(v.asks.filter((a) => a.kind === "original").map((a) => a.no));
    return { ...s, photos: [...s.photos.filter((p) => !replaced.has(p.no)), ...extra] };
  };
  it("holds", () => {
    let asked = 0;
    for (let i = 0; i < 400; i++) {
      const birth = rnd(3) ? "1990-04-02" : day("2005-01-01", rnd(1000));
      const b = brief({ chatCopies: !rnd(2), gapMonths: [6, 12, 24][rnd(3)] });
      const photos: Photo[] = [
        ...Array.from({ length: rnd(4) }, () => today(rnd(3) ? {} : { sharp: 1 })),
        ...Array.from({ length: rnd(4) }, () => turned("left", [0, 25, -25][rnd(3)], [0, 25, -25][rnd(3)])),
        ...Array.from({ length: rnd(6) }, () => {
          const d = day("2016-01-01", rnd(4010));
          const k = rnd(4);
          return k === 0 ? old(null, d) : k === 1 ? old(null, d, `IMG-${day(d, rnd(300)).replaceAll("-", "")}-WA0001.jpg`) : old(d);
        }),
      ];
      const s = set(photos, birth);
      const v = judge(s, b);
      if (v.state !== "ask") continue;
      asked++;
      const done = answer(s, b);
      expect(judge(done, b).state, JSON.stringify({ i, asks: v.asks, birth, b })).toBe("pay");
      // The shortest list, from counting alone: what each tray lacks, and for the year 1 or 2 old photos.
      const n = s.photos.length - (done.photos.length - v.asks.length);
      for (let k = 0; k < v.asks.length; k++) {
        const short = { ...done, photos: done.photos.filter((_, j) => j !== s.photos.length - n + k) };
        expect(judge(short, b).state).toBe("ask");
      }
      const r = (role: string) => v.kept.filter((k) => k.role === role).length;
      const olds = v.kept.filter((k) => k.role === "old");
      const lack = Math.max(0, 2 - r("recent")) + Math.max(0, 2 - r("pose"));
      const one = olds.some((k) => (k.date!.from && addMonths(k.date!.from, -b.gapMonths) >= v.window.from) ||
        addMonths(k.date!.to!, b.gapMonths) <= v.window.to);
      const gapNeeds = v.gap.ok ? 0 : one ? 1 : 2;
      expect(v.asks.length).toBe(lack + Math.max(3 - olds.length, gapNeeds));
    }
    expect(asked).toBeGreaterThan(200);
  });
});
