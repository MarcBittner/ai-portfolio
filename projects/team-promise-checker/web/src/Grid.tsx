import { useState } from "react";
import { dateOf, finish, words } from "./data";
import { HORIZON } from "./engine";
import type { Slot, Team } from "./types";

const COLORS = ["#2b4c9b", "#b4541a", "#287a68", "#6d5a86", "#8a6d10", "#9c2f55", "#3f6f8f", "#5a6b2a"];

export function Grid({ team, slots, path }: { team: Team; slots: Slot[]; path: string[] }) {
  const [picked, setPicked] = useState<string | null>(null);
  const last = Math.max(20, ...slots.map((s) => (s.end < HORIZON ? s.end : s.start + 5)));
  const weeks = Math.ceil(last / 5), span = weeks * 5;
  const at = (d: number) => `${(Math.min(d, span) / span) * 100}%`;
  const ids = [...team.projects.map((p) => p.id)].sort();
  const color = (project: string) => COLORS[ids.indexOf(project) % COLORS.length];
  const slot = slots.find((s) => s.task === picked) ?? slots.find((s) => s.task === path[0]);
  const task = team.tasks.find((t) => t.id === slot?.task);
  const titleOf = (id: string) => team.tasks.find((t) => t.id === id)?.title ?? "";
  function reason(s: Slot): string {
    const before = slots.find((x) => x.task === s.waitedFor);
    if (before) return `Ready on ${finish(team.today, s.ready + 1)}, but it waited until ${before.person} had finished "${titleOf(before.task)}"${s.start > before.end ? " and was back from leave" : ""}.`;
    if (s.start > s.ready) return `Ready on ${finish(team.today, s.ready + 1)}, but it waited until ${s.person} was back from leave.`;
    return s.after ? `It started when "${titleOf(s.after)}" was done.` : "It can start at once.";
  }
  return (
    <>
      <div className="scroll">
        <div className="grid" style={{ minWidth: 150 + weeks * 62 }}>
          <div className="line head"><span />
            <div>{Array.from({ length: weeks }, (_, w) => <i key={w} style={{ left: at(w * 5), width: at(5) }}>{words(dateOf(team.today, w * 5 + 1))}</i>)}</div></div>
          {team.people.map((p) => (
            <div className="line" key={p.name}>
              <span><b>{p.name}</b><small>{p.role}{p.support > 0 ? `, ${Math.round(p.support * 100)}% support` : ""}</small></span>
              <div style={{ backgroundSize: `${100 / weeks}% 100%` }}>
                {p.awayDays > 0 && p.awayFrom < span && <em style={{ left: at(p.awayFrom), width: at(Math.min(p.awayDays, span - p.awayFrom)) }}>away</em>}
                {slots.filter((s) => s.person === p.name || s.helper === p.name).map((s) => {
                  const t = team.tasks.find((x) => x.id === s.task)!;
                  return <button key={s.task} className={path.includes(s.task) ? "on" : ""} aria-pressed={slot === s} title={t.title} onClick={() => setPicked(s.task)}
                    style={{ left: at(s.start), width: at(Math.min(s.end, span) - s.start), background: color(t.project) }}>{t.title}</button>;
                })}
              </div>
            </div>))}
        </div>
      </div>
      <p className="legend">{team.projects.map((p) => <span key={p.id}><i style={{ background: color(p.id) }} />{p.name}</span>)}</p>
      {slot && task && (
        <p className="picked" aria-live="polite"><b>{task.title}</b> ({task.skill}, estimated {task.days} days of work). {slot.person}{slot.helper ? ` and ${slot.helper}` : ""}, {finish(team.today, slot.start + 1)} to {finish(team.today, slot.end)}.{" "}
          {reason(slot)}</p>)}
    </>
  );
}
