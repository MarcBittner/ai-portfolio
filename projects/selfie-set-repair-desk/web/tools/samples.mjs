// The invented sets: how each head is rendered, what the phone would have written into the file, what the contributor typed.
const P = (tray, file, r, rest = {}) => ({ tray, file, r, ...rest });
const cam = (camera) => ({ camera });
export const SETS = [
  {
    id: "2041", birth: "1991-03-14", sent: "2026-12-29T18:42:00-05:00", lang: "en",
    who: { skin: "#c98f6b", hair: "#2b1d16", eye: "#4a2f1c", lip: "#a5534a", style: "short", wide: 1 },
    photos: [
      P("recent", "IMG_2210.jpg", { yaw: 2, pitch: 1 }, cam("2026-12-29T18:30:12")),
      P("recent", "IMG_2211.jpg", { yaw: -4, pitch: -2, shift: 1 }, cam("2026-12-29T18:31:40")),
      P("pose", "IMG_2212.jpg", { yaw: -27, pitch: 0 }, { asked: "left", ...cam("2026-12-29T18:33:02") }),
      P("pose", "IMG_2213.jpg", { yaw: 28, pitch: 1 }, { asked: "right", ...cam("2026-12-29T18:33:20") }),
      P("pose", "IMG_2214.jpg", { yaw: 1, pitch: 24 }, { asked: "up", ...cam("2026-12-29T18:33:41") }),
      P("old", "IMG_2216.jpg", { yaw: 5, pitch: 2, print: true }, { typed: "2017-06-10", ...cam("2026-12-29T18:36:55") }),
      P("old", "image0.jpeg", { yaw: -8, pitch: 0 }, { typed: "2019-08-17" }),
      P("old", "IMG_1502.jpg", { yaw: 3, pitch: -3 }, { typed: "2026-02-14", ...cam("2026-02-14T13:05:00") }),
      P("old", "IMG_1688.jpg", { yaw: 10, pitch: 0 }, { typed: "2026-05-30", ...cam("2026-05-30T19:22:08") }),
      P("old", "IMG_1840.jpg", { yaw: -6, pitch: 4 }, { typed: "2026-08-09", ...cam("2026-08-09T11:47:31") }),
      P("old", "IMG_2077.jpg", { yaw: 0, pitch: 0 }, { typed: "2026-11-15", ...cam("2026-11-15T16:10:10") }),
    ],
    replies: [P("old", "IMG_0417.jpg", { like: 7 }, { answers: "7", at: "2026-12-30T07:15:00-05:00", typed: "2019-08-17", ...cam("2019-08-21T15:20:44") })],
  },
  {
    id: "2042", birth: "1984-07-02", sent: "2026-12-28T09:10:00+01:00", lang: "es",
    who: { skin: "#e2b595", hair: "#6b3d22", eye: "#4b6b57", lip: "#b9655c", style: "long", wide: 0.95 },
    photos: [
      P("recent", "DSC_0311.jpg", { yaw: 0, pitch: 0 }, cam("2026-12-28T08:51:00")),
      P("recent", "DSC_0312.jpg", { yaw: 6, pitch: 2 }, cam("2026-12-28T08:52:10")),
      P("recent", "DSC_0313.jpg", { yaw: -3, pitch: 0, dark: true }, cam("2026-12-28T08:53:30")),
      P("pose", "DSC_0314.jpg", { yaw: 26, pitch: 0 }, { asked: "left", ...cam("2026-12-28T08:55:00") }),
      P("pose", "DSC_0315.jpg", { yaw: -30, pitch: 2 }, { asked: "right", ...cam("2026-12-28T08:55:20") }),
      P("pose", "DSC_0316.jpg", { yaw: 2, pitch: -25 }, { asked: "down", ...cam("2026-12-28T08:55:44") }),
      P("old", "DSC_0871.jpg", { yaw: 7, pitch: 0 }, { typed: "2017-05-20", ...cam("2017-05-20T12:00:00") }),
      P("old", "DSC_1204.jpg", { yaw: -5, pitch: 3 }, { typed: "2019-12-24", ...cam("2019-12-24T20:14:09") }),
      P("old", "IMG-20191226-WA0003.jpg", { like: 8, chat: true }, { typed: "2019-12-24" }),
      P("old", "DSC_1533.jpg", { yaw: 2, pitch: -4 }, { typed: "2022-07-10", ...cam("2021-07-11T18:30:00") }),
      P("old", "DSC_1690.jpg", { yaw: 0, pitch: 2, blur: true }, { typed: "2022-10-01", ...cam("2022-10-01T22:41:00") }),
      P("old", "DSC_1802.jpg", { yaw: 12, pitch: 0 }, { typed: "2023-04-02", ...cam("2023-04-02T10:05:00") }),
      P("old", "DSC_2044.jpg", { yaw: -4, pitch: 0, two: true }, { typed: "2024-03-16", ...cam("2024-03-16T21:12:00") }),
      P("old", "DSC_2101.jpg", { yaw: -10, pitch: 2 }, { typed: "2024-06-30", ...cam("2024-06-30T17:00:00") }),
      P("old", "DSC_2377.jpg", { yaw: 4, pitch: 5 }, { typed: "2025-09-14", ...cam("2025-09-14T09:33:00") }),
    ],
  },
  {
    id: "2043", birth: "2008-05-10", sent: "2026-12-29T20:05:00+01:00", lang: "de",
    who: { skin: "#f0cdb4", hair: "#c9a15a", eye: "#4d7293", lip: "#c77a72", style: "bun", wide: 0.97 },
    photos: [
      P("recent", "20261229_195512.jpg", { yaw: 1, pitch: 0 }, cam("2026-12-29T19:55:12")),
      P("recent", "20261229_195530.jpg", { yaw: -5, pitch: 3 }, cam("2026-12-29T19:55:30")),
      P("pose", "20261229_195702.jpg", { yaw: 29, pitch: 0 }, { asked: "left", ...cam("2026-12-29T19:57:02") }),
      P("pose", "20261229_195720.jpg", { yaw: 0, pitch: 23 }, { asked: "up", ...cam("2026-12-29T19:57:20") }),
      P("old", "20220703_141000.jpg", { yaw: 5, pitch: 0 }, { typed: "2022-07-03", ...cam("2022-07-03T14:10:00") }),
      P("old", "20241225_183000.jpg", { yaw: -7, pitch: 1 }, { typed: "2024-12-25", ...cam("2024-12-25T18:30:00") }),
      P("old", "20260102_111500.jpg", { yaw: 3, pitch: 4 }, { typed: "2026-01-02", ...cam("2026-01-02T11:15:00") }),
      P("old", "20260815_160000.jpg", { yaw: 9, pitch: 0 }, { typed: "2026-08-15", ...cam("2026-08-15T16:00:00") }),
      P("old", "20261031_201000.jpg", { yaw: 0, pitch: -3 }, { typed: "2026-10-31", ...cam("2026-10-31T20:10:00") }),
    ],
  },
  {
    id: "2044", birth: "1979-11-23", sent: "2026-12-30T01:20:00+13:00", lang: "en",
    who: { skin: "#7d5138", hair: "#171212", eye: "#2c1a10", lip: "#7c3f3b", style: "short", wide: 1.05 },
    photos: [
      P("recent", "PXL_20261230_010510.jpg", { yaw: 0, pitch: 2 }, cam("2026-12-30T01:05:10")),
      P("recent", "PXL_20261230_010633.jpg", { yaw: 7, pitch: 0 }, cam("2026-12-30T01:06:33")),
      P("pose", "PXL_20261230_010801.jpg", { yaw: 0, pitch: 25 }, { asked: "up", ...cam("2026-12-30T01:08:01") }),
      P("pose", "PXL_20261230_010822.jpg", { yaw: 1, pitch: -24 }, { asked: "down", ...cam("2026-12-30T01:08:22") }),
      P("old", "IMG-20180311-WA0007.jpg", { yaw: -6, pitch: 0, chat: true }, { typed: "2018-01-20" }),
      P("old", "IMG-20200705-WA0012.jpg", { yaw: 4, pitch: 3, chat: true }, { typed: "2020-07-04" }),
      P("old", "PXL_20260120_093000.jpg", { yaw: 8, pitch: 0 }, { typed: "2026-01-20", ...cam("2026-01-20T09:30:00") }),
      P("old", "PXL_20260905_174500.jpg", { yaw: -3, pitch: -2 }, { typed: "2026-09-05", ...cam("2026-09-05T17:45:00") }),
    ],
    replies: [
      P("old", "PXL_20180120_122000.jpg", { like: 5 }, { answers: "5", at: "2026-12-30T19:00:00+13:00", typed: "2018-01-20", ...cam("2018-01-20T12:20:00") }),
      P("old", "PXL_20200704_160000.jpg", { like: 6 }, { answers: "6", at: "2026-12-30T19:00:00+13:00", typed: "2020-07-04", ...cam("2020-07-04T16:00:00") }),
    ],
  },
  {
    id: "2045", birth: "2000-01-30", sent: "2026-12-30T14:00:00-03:00", lang: "es",
    who: { skin: "#b07a56", hair: "#3a2415", eye: "#3b2415", lip: "#a2544f", style: "long", wide: 0.96 },
    photos: [
      P("recent", "IMG_7701.jpg", { yaw: -2, pitch: 0 }, cam("2026-12-30T13:41:00")),
      P("recent", "IMG_7420.jpg", { yaw: 5, pitch: 3 }, cam("2026-11-02T10:12:00")),
      P("pose", "IMG_7702.jpg", { yaw: 30, pitch: 0 }, { asked: "left", ...cam("2026-12-30T13:42:30") }),
      P("pose", "IMG_7703.jpg", { yaw: -7, pitch: 0 }, { asked: "right", ...cam("2026-12-30T13:42:51") }),
      P("old", "IMG_1120.jpg", { yaw: 0, pitch: 0 }, { typed: "2021-04-18", ...cam("2021-04-18T15:00:00") }),
      P("old", "IMG_4415.jpg", { yaw: -9, pitch: 2 }, { typed: "2024-02-11", ...cam("2024-02-11T12:25:00") }),
    ],
    replies: [
      P("pose", "IMG_7734.jpg", { yaw: -28, pitch: 0 }, { answers: "turn", at: "2026-12-31T10:00:00-03:00", asked: "right", ...cam("2026-12-31T09:52:00") }),
    ],
  },
];
export const name = (set, i, reply) => `${set.id}-${reply ? "r" : ""}${i + 1}.jpg`;
