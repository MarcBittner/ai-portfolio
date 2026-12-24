import type { Level } from "./types";

/** Invented month: November 2026 for three outside providers, reviewed on Monday 14 December. */
export const SAMPLE_TODAY = "2026-12-14";

export const SAMPLE_CONTRACT = `# What each contract says. Change a number and the advice follows.
month: 2026-11
timezone: America/Los_Angeles
currency: USD
providers:
  - name: Norvane Networks
    service: Office network and Wi-Fi
    groups: [Norvane NOC, Norvane Field]
    monthly_fee: 48000
    credit_cap_percent: 15
    report_received: 2026-12-03
    dispute_days: 10          # business days after the report arrives
    service_hours: { days: [Mon, Tue, Wed, Thu, Fri], from: "08:00", to: "18:00" }
    holidays: [2026-11-26, 2026-11-27, 2026-12-25]
    pause_reasons: [Awaiting Caller, Awaiting Change]
    reopen_days: 5            # reopened within this: the clock carries on
    low_volume: { below: 10, misses_allowed: 1 }
    levels:
      P1: { hours: 4, clock: 24x7, credits: [{ below: 95, percent: 6 }] }
      P2: { hours: 8, clock: 24x7, credits: [{ below: 95, percent: 4 }, { below: 90, percent: 8 }, { below: 80, percent: 12 }] }
      P3: { hours: 20, clock: business, credits: [{ below: 90, percent: 4 }] }
    failed_months_before: { P2: 2 }   # in the last five months
    plan_after: 3                     # failed months in six that allow an improvement plan
    clauses:
      hold-after-reply: Schedule C 4.2
      hold-not-asked: Schedule C 4.2
      hold-reason: Schedule C 4.1
      reopen: Schedule C 5.1
      handoff: Schedule C 5.3
      downgrade: Schedule C 2.4
      missing: Schedule C 7.1

  - name: Pellworth Endpoint
    service: Laptops, phones and device management
    groups: [Pellworth Devices, Pellworth Packaging]
    monthly_fee: 62000
    credit_cap_percent: 12
    report_received: 2026-12-04
    dispute_days: 10
    service_hours: { days: [Mon, Tue, Wed, Thu, Fri], from: "08:00", to: "18:00" }
    holidays: [2026-11-26, 2026-11-27, 2026-12-25]
    pause_reasons: [Awaiting Caller, Awaiting Change, Awaiting Vendor]
    reopen_days: 5
    low_volume: { below: 10, misses_allowed: 1 }
    levels:
      P2: { hours: 8, clock: 24x7, credits: [{ below: 95, percent: 5 }] }
      P3: { hours: 20, clock: business, credits: [{ below: 90, percent: 4 }, { below: 80, percent: 8 }] }
    failed_months_before: { P3: 0 }
    plan_after: 3

  - name: Quillmere Rooms
    service: Conference room technology
    groups: [Quillmere Support]
    monthly_fee: 18500
    credit_cap_percent: 10
    report_received: 2026-12-03
    dispute_days: 5
    service_hours: { days: [Mon, Tue, Wed, Thu, Fri], from: "08:00", to: "18:00" }
    holidays: [2026-11-26, 2026-11-27, 2026-12-25]
    pause_reasons: [Awaiting Caller]
    reopen_days: 5
    low_volume: { below: 10, misses_allowed: 1 }
    levels:
      P2: { hours: 8, clock: 24x7, credits: [{ below: 95, percent: 5 }] }
      P3: { hours: 20, clock: business, credits: [{ below: 90, percent: 4 }] }
`;

type Line = [at: string, side: string, field: string, value: string];
interface Draft {
  opened: string;
  level: Level;
  title: string;
  lines: Line[];
  /** What the provider wrote in its report, or null when it left the ticket out. */
  report: { provider: string; level: Level; minutes: number; met: boolean } | null;
}

// All sample times are after the clock change of 1 November, so local time is UTC-8 throughout.
const toUtc = (local: string) => Date.parse(`2026-${local.replace(" ", "T")}:00-08:00`);
const stamp = (at: number) => new Date(at).toISOString().slice(0, 19).replace("T", " ");
const localStamp = (at: number) => new Date(at - 8 * 3_600_000).toISOString().slice(5, 16).replace("T", " ");

const NORVANE = "Norvane Networks";
const PELLWORTH = "Pellworth Endpoint";
const QUILLMERE = "Quillmere Rooms";

const crafted: Draft[] = [
  {
    opened: "11-10 08:50",
    level: "P2",
    title: "Remote staff drop off the VPN every few minutes",
    lines: [
      ["11-10 09:00", "us", "assignment_group", "Norvane NOC"],
      ["11-10 09:10", "provider", "state", "In Progress"],
      ["11-10 11:00", "provider", "comments", "Which home network were you on when it dropped?"],
      ["11-10 11:00", "provider", "hold_reason", "Awaiting Caller"],
      ["11-10 11:00", "provider", "state", "On Hold"],
      ["11-10 11:40", "caller", "comments", "Three of us on different ones. Details are in the attached list."],
      ["11-10 20:30", "provider", "state", "In Progress"],
      ["11-10 22:00", "provider", "state", "Resolved"],
    ],
    report: { provider: NORVANE, level: "P2", minutes: 210, met: true },
  },
  {
    opened: "11-12 07:45",
    level: "P2",
    title: "No Wi-Fi on the east side of level 14",
    lines: [
      ["11-12 08:00", "us", "assignment_group", "Norvane NOC"],
      ["11-12 08:20", "provider", "state", "In Progress"],
      ["11-12 10:00", "provider", "hold_reason", "Awaiting Caller"],
      ["11-12 10:00", "provider", "state", "On Hold"],
      ["11-13 08:30", "provider", "state", "In Progress"],
      ["11-13 11:00", "provider", "state", "Resolved"],
    ],
    report: { provider: NORVANE, level: "P2", minutes: 270, met: true },
  },
  {
    opened: "11-17 12:40",
    level: "P2",
    title: "Second office circuit down, running on backup",
    lines: [
      ["11-17 13:00", "us", "assignment_group", "Norvane NOC"],
      ["11-17 13:15", "provider", "state", "In Progress"],
      ["11-17 14:30", "provider", "comments", "We have opened a case with our carrier."],
      ["11-17 14:30", "provider", "hold_reason", "Awaiting Vendor"],
      ["11-17 14:30", "provider", "state", "On Hold"],
      ["11-18 09:30", "provider", "state", "In Progress"],
      ["11-18 12:00", "provider", "state", "Resolved"],
    ],
    report: { provider: NORVANE, level: "P2", minutes: 240, met: true },
  },
  {
    opened: "11-05 13:20",
    level: "P2",
    title: "Badge readers offline at the loading dock",
    lines: [
      ["11-05 13:30", "us", "assignment_group", "Norvane Field"],
      ["11-05 14:00", "provider", "state", "In Progress"],
      ["11-06 03:30", "provider", "state", "Resolved"],
    ],
    report: null,
  },
  {
    opened: "11-22 15:50",
    level: "P2",
    title: "Guest network hands out no addresses",
    lines: [
      ["11-22 16:00", "us", "assignment_group", "Norvane NOC"],
      ["11-23 07:30", "provider", "state", "In Progress"],
      ["11-23 13:00", "provider", "state", "Resolved"],
    ],
    report: null,
  },
  {
    opened: "11-19 06:50",
    level: "P2",
    title: "Finance floor loses the file share over the wired network",
    lines: [
      ["11-19 07:00", "us", "assignment_group", "Norvane NOC"],
      ["11-19 07:25", "provider", "state", "In Progress"],
      ["11-19 16:30", "provider", "priority", "3"],
      ["11-20 11:00", "provider", "state", "Resolved"],
    ],
    report: { provider: NORVANE, level: "P3", minutes: 780, met: true },
  },
  {
    opened: "11-02 08:45",
    level: "P3",
    title: "Printer network unreachable from level 9",
    lines: [
      ["11-02 09:00", "us", "assignment_group", "Norvane Field"],
      ["11-02 10:00", "provider", "state", "In Progress"],
      ["11-03 17:00", "provider", "state", "Resolved"],
      ["11-05 09:00", "caller", "comments", "It stopped again this morning."],
      ["11-05 09:00", "caller", "state", "In Progress"],
      ["11-05 15:00", "provider", "state", "Resolved"],
    ],
    report: { provider: NORVANE, level: "P3", minutes: 360, met: true },
  },
  {
    opened: "11-24 07:55",
    level: "P1",
    title: "Core switch restart takes down two floors",
    lines: [
      ["11-24 08:00", "us", "assignment_group", "Norvane NOC"],
      ["11-24 08:05", "provider", "state", "In Progress"],
      ["11-24 11:00", "provider", "assignment_group", "Pellworth Devices"],
      ["11-24 11:40", "provider", "assignment_group", "Norvane NOC"],
      ["11-24 13:30", "provider", "state", "Resolved"],
    ],
    report: { provider: NORVANE, level: "P1", minutes: 110, met: true },
  },
  {
    opened: "11-16 09:00",
    level: "P3",
    title: "New laptops get no network until the second restart",
    lines: [
      ["11-16 09:30", "us", "assignment_group", "Norvane NOC"],
      ["11-17 10:30", "provider", "assignment_group", "Pellworth Devices"],
      ["11-19 09:00", "provider", "assignment_group", "Norvane NOC"],
      ["11-19 16:00", "provider", "state", "Resolved"],
    ],
    report: { provider: NORVANE, level: "P3", minutes: 420, met: true },
  },
  {
    opened: "11-09 09:00",
    level: "P3",
    title: "New starter laptops fail the compliance check",
    lines: [
      ["11-09 09:10", "us", "assignment_group", "Pellworth Devices"],
      ["11-09 10:00", "provider", "state", "In Progress"],
      ["11-10 09:00", "provider", "assignment_group", "Endpoint Engineering"],
      ["11-11 11:00", "us", "assignment_group", "Pellworth Devices"],
      ["11-12 10:00", "provider", "state", "Resolved"],
    ],
    report: { provider: PELLWORTH, level: "P3", minutes: 1850, met: false },
  },
  {
    opened: "11-04 08:50",
    level: "P3",
    title: "Room display on level 11 stays black",
    lines: [
      ["11-04 09:00", "us", "assignment_group", "Quillmere Support"],
      ["11-04 11:00", "provider", "hold_reason", "Awaiting Caller"],
      ["11-04 11:00", "provider", "state", "On Hold"],
      ["11-06 15:00", "provider", "state", "In Progress"],
      ["11-06 16:00", "provider", "state", "Resolved"],
    ],
    report: { provider: QUILLMERE, level: "P3", minutes: 180, met: true },
  },
  {
    opened: "11-16 09:45",
    level: "P3",
    title: "Ceiling microphones pick up the next room",
    lines: [
      ["11-16 10:00", "us", "assignment_group", "Quillmere Support"],
      ["11-16 11:00", "provider", "comments", "Is this in the large or the small boardroom?"],
      ["11-16 11:00", "provider", "hold_reason", "Awaiting Caller"],
      ["11-16 11:00", "provider", "state", "On Hold"],
      ["11-16 11:30", "caller", "comments", "The large one."],
      ["11-19 09:00", "provider", "state", "In Progress"],
      ["11-19 10:00", "provider", "state", "Resolved"],
    ],
    report: { provider: QUILLMERE, level: "P3", minutes: 120, met: true },
  },
  {
    opened: "11-03 12:50",
    level: "P2",
    title: "Video calls fail in every room on level 12",
    lines: [
      ["11-03 13:00", "us", "assignment_group", "Quillmere Support"],
      ["11-03 14:00", "provider", "comments", "Has anyone unplugged the room controller?"],
      ["11-03 14:00", "provider", "hold_reason", "Awaiting Caller"],
      ["11-03 14:00", "provider", "state", "On Hold"],
      ["11-03 14:20", "caller", "comments", "No, all of them are powered."],
      ["11-04 08:00", "provider", "state", "In Progress"],
      ["11-04 09:00", "provider", "state", "Resolved"],
    ],
    report: { provider: QUILLMERE, level: "P2", minutes: 120, met: true },
  },
];

const TITLES: Record<string, string[]> = {
  [NORVANE]: [
    "Slow Wi-Fi in the open plan area",
    "Desk port dead after a move",
    "VPN asks for sign-in twice",
    "Access point offline",
    "Firewall blocks a supplier portal",
    "Voice calls break up on level 10",
  ],
  [PELLWORTH]: [
    "Laptop does not enrol in device management",
    "Disk encryption key missing",
    "Phone lost, needs a remote wipe",
    "App install stuck at pending",
    "Security agent reports out of date",
    "Docking station not detected",
  ],
  [QUILLMERE]: [
    "Room panel shows the wrong calendar",
    "Camera does not follow the speaker",
    "No sound from the table speakers",
    "Screen sharing drops",
  ],
};
const WEEKDAYS = [2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 16, 17, 18, 19, 20, 23, 24, 25, 30];
const two = (n: number) => String(n).padStart(2, "0");

/** Tickets on which provider and contract agree. The clock is known because we choose it. */
function ordinary(): Draft[] {
  let seed = 73;
  const random = () => {
    seed = (seed * 48271) % 2147483647;
    return seed / 2147483647;
  };
  const between = (a: number, b: number) => a + Math.floor(random() * (b - a + 1));
  const out: Draft[] = [];

  const onTime = (provider: string, group: string, level: Level, n: number, longest: number) => {
    for (let i = 0; i < n; i++) {
      const day = WEEKDAYS[between(0, WEEKDAYS.length - 1)];
      const routed = toUtc(`11-${two(day)} ${two(between(8, 10))}:${two(between(0, 59))}`);
      const clock = between(25, longest);
      const pause = i % 4 === 0 ? between(15, 60) : 0;
      const at = (minutes: number) => localStamp(routed + minutes * 60_000);
      const lines: Line[] = [
        [at(0), "us", "assignment_group", group],
        [at(5), "provider", "state", "In Progress"],
      ];
      if (pause)
        lines.push(
          [at(12), "provider", "comments", "Can you tell us when this started?"],
          [at(12), "provider", "hold_reason", "Awaiting Caller"],
          [at(12), "provider", "state", "On Hold"],
          [at(12 + pause), "caller", "comments", "This morning."],
          [at(12 + pause), "caller", "state", "In Progress"],
        );
      lines.push([at(clock + pause), "provider", "state", "Resolved"]);
      const titles = TITLES[provider];
      out.push({ opened: at(-between(3, 12)), level, title: titles[i % titles.length], lines, report: { provider, level, minutes: clock, met: true } });
    }
  };
  // Routed at 08:00, resolved two service days later at 10:00: 10 + 10 + 2 hours against 20.
  const lateP3 = (provider: string, group: string, days: number[]) => {
    for (const day of days)
      out.push({
        opened: `11-${two(day)} 07:50`,
        level: "P3",
        title: TITLES[provider][day % TITLES[provider].length],
        lines: [
          [`11-${two(day)} 08:00`, "us", "assignment_group", group],
          [`11-${two(day)} 08:30`, "provider", "state", "In Progress"],
          [`11-${two(day + 2)} 10:00`, "provider", "state", "Resolved"],
        ],
        report: { provider, level: "P3", minutes: 1320, met: false },
      });
  };

  onTime(NORVANE, "Norvane NOC", "P1", 5, 200);
  onTime(NORVANE, "Norvane NOC", "P2", 24, 420);
  onTime(NORVANE, "Norvane Field", "P3", 35, 360);
  lateP3(NORVANE, "Norvane Field", [4, 17]);
  out.push({
    opened: "11-13 20:50",
    level: "P2",
    title: "Core firewall cluster out of sync",
    lines: [
      ["11-13 21:00", "us", "assignment_group", "Norvane NOC"],
      ["11-13 21:20", "provider", "state", "In Progress"],
      ["11-14 08:40", "provider", "state", "Resolved"],
    ],
    report: { provider: NORVANE, level: "P2", minutes: 700, met: false },
  });
  onTime(PELLWORTH, "Pellworth Devices", "P2", 14, 420);
  onTime(PELLWORTH, "Pellworth Packaging", "P3", 39, 360);
  lateP3(PELLWORTH, "Pellworth Devices", [3, 10, 16, 18]);
  onTime(QUILLMERE, "Quillmere Support", "P2", 7, 420);
  onTime(QUILLMERE, "Quillmere Support", "P3", 19, 360);
  lateP3(QUILLMERE, "Quillmere Support", [11]);
  return out;
}

const cell = (v: string) => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);

function build(): { history: string; report: string } {
  const drafts = [...crafted, ...ordinary()].sort((a, b) => toUtc(a.opened) - toUtc(b.opened));
  const history = ["number,at,user,side,field,new_value"];
  const report: string[] = [];
  drafts.forEach((d, i) => {
    const number = `INC00${41200 + i * 3}`;
    const opening: Line[] = [
      [d.opened, "caller", "short_description", d.title],
      [d.opened, "caller", "priority", d.level.slice(1)],
      [d.opened, "caller", "state", "New"],
      [d.opened, "us", "assignment_group", "Service Desk"],
    ];
    let group = "service-desk";
    for (const [at, side, field, value] of [...opening, ...d.lines]) {
      const user = side === "caller" ? "caller" : side === "us" ? "service-desk" : group;
      if (field === "assignment_group") group = value.toLowerCase().replace(/ /g, "-");
      history.push([number, stamp(toUtc(at)), user, side, field, value].map(cell).join(","));
    }
    if (d.report) report.push([d.report.provider, number, d.report.level, d.report.minutes, d.report.met ? "yes" : "no"].join(","));
  });
  report.sort();
  return { history: history.join("\n") + "\n", report: ["provider,number,priority,clock_minutes,met", ...report].join("\n") + "\n" };
}

const built = build();
export const SAMPLE_HISTORY = built.history;
export const SAMPLE_REPORT = built.report;
