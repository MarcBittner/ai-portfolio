export type Role = "controller" | "login" | "compute";
export type Key = "inventory" | "slurm" | "openmpi" | "services" | "jobs" | Role;
export type Files = Record<Key, string>;
export type Fault = { file: Key; name: string; line: number; text: string };
export type Stop = { line: number; text: string; ports: string; sources: string; path: number[] };
export type Need = {
  id: string; from: string; to: Role; only: string | null; proto: string; ports: string; why: string; breaks: string; asks: string;
  picks: boolean; total: number; open: number; state: "open" | "part" | "closed"; line: number; stops: Stop[];
};
export type Door = { role: Role; line: number; text: string; ports: string; protos: string; strangers: number; own: number; anywhere: boolean };
export type Hit = { id: string; name: string; ends: string | null; hosts: string[]; srun: boolean; mpi: boolean };
export type Group = { hosts: string[]; at: string | null; job: string | null; name: string | null };
export type Answer = {
  hosts: Record<Role, number>; needs: Need[]; doors: Door[]; notes: string[]; added: { file: string; lines: string[] }[];
  files: Record<Role, string>; bridged: Record<Role, string>;
  held: { needs: number; stopped: number; doors: number; bridge_stopped: number };
  bridge: { to: Role; from: string }[]; rollout: { jobs: number; hit: Hit[]; hosts: Group[] };
};
export type Sample = { files: Files; names: Record<Key, string> };
