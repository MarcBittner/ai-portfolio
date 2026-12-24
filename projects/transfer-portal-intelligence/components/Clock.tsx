"use client";
import { Act } from "./Act";

export function Clock({ day, date, last }: { day: number; date: string; last: number }) {
  return (
    <div className="clock">
      <span>Day {day} of {last} · {date}</span>
      {day < last ? <Act url="/api/advance" label="Advance one day" busy="Running feeds" /> : <span className="muted" style={{ color: "#cfe0f7" }}>End of the demo window</span>}
      <Act url="/api/reset" label="Reset sample data" busy="Resetting" className="ghost" />
    </div>
  );
}
