export interface Service {
  id: string; label: string; virtual: string; east_users: number; west_users: number; failing_pct: number;
  signins_per_min: number; sessions_per_server: number | null; licence: number | null; conns_per_user: number;
  sla_minutes: number; needs: string[]; waf_exception: { by: string; minutes: number } | null; pinned: boolean;
}
export interface Scenario {
  title: string; east_name: string; west_name: string; now: string; elapsed: number; repair: number; approval: number;
  dns: number; engineers: number; min_saving_pct: number; fix_minutes: Record<string, number>; services: Service[];
  east_conf: string; west_conf: string;
}
export interface Excerpt { object: string; line: number; text: string }
export interface Finding {
  kind: string; title: string; detail: string; stops: boolean; east: Excerpt | null; west: Excerpt | null;
}
export interface Fix {
  id: string; kind: string; title: string; command: string; minutes: number; required: boolean; owner: string;
}
export interface Step { id: string; engineer: number; start: number; end: number }
export interface Advice {
  id: string; label: string; virtual: string; users: number; failing_pct: number;
  decision: "move_all" | "move_part" | "hold" | "done"; moved: number; left: number; cutover: number; lost: number;
  hold_lost: number; break_even: number | null; schedule: Step[]; queue_end: number | null; back_at: number | null;
  sla_in: number; without_service: number; room: number; reason: string; findings: Finding[]; fixes: Fix[];
  limits: { kind: string; label: string; users: number; detail: string }[];
}
export interface Assessment {
  services: Advice[]; headline: string; note: string;
  plans: {
    hold: { lost: number; without_service: number };
    blind: { lost: number; without_service: number; reasons: string[] };
    advice: { lost: number; without_service: number };
  };
  outlook: { repair: number; moved: Record<string, number> }[];
}
export interface Reading {
  label: string; moved: number; expected: number; connected: number; verdict: string; rate: number | null;
  reason: string; options: { id: string; label: string; lost: number | null; how: string }[]; next: Scenario | null;
}
