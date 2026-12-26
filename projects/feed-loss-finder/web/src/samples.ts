import type { Limits } from "./engine/advice";

export type Incident = {
  id: string;
  name: string;
  feed: string;
  report: string;
  ping: string;
  limits: Limits;
  rounds: { file: string; label: string }[];
};

/** The sites and reports are invented. The ping results and the captures come from the lab in lab/record.py. */
export const INCIDENTS: Incident[] = [
  {
    id: "tunnel", name: "Black picture, ping is fine", feed: "Mast camera to command post, over a VPN tunnel and a low-orbit satellite terminal",
    report: "“No picture since the tunnel came up. The network is fine, I can ping the camera.”",
    ping: "5 of 5 answered, 94 ms", limits: { rttMs: 94, maxDelayMs: 1000 },
    rounds: [
      { file: "tunnel-1", label: "As found" },
      { file: "tunnel-2", label: "After the packet size change" },
      { file: "tunnel-3", label: "After the bitrate change" },
    ],
  },
  {
    id: "fade", name: "Picture freezes on the satellite link", feed: "Vehicle camera to operations room, over a high-orbit satellite link",
    report: "“It freezes every few seconds. We turned the quality down and it still does it.”",
    ping: "5 of 5 answered, 603 ms", limits: { rttMs: 603, maxDelayMs: 3000 },
    rounds: [{ file: "fade-1", label: "As found" }, { file: "fade-2", label: "After the move to SRT" }],
  },
  {
    id: "switch", name: "Blocky picture, everyone blames the radio", feed: "Gate camera to guard room, over a VPN tunnel",
    report: "“The radio link is bad again. Can you send a new antenna?”",
    ping: "5 of 5 answered, 83 ms", limits: { rttMs: 83, maxDelayMs: 1000 },
    rounds: [{ file: "switch-1", label: "As found" }],
  },
];
