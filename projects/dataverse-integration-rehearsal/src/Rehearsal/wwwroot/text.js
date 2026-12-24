export const num = (n) => Number(n).toLocaleString("en-US", { maximumFractionDigits: 1 });
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
export function clock(job, minute, seconds = false) {
  const [h, m] = job.startsAt.split(":").map(Number);
  const total = seconds ? Math.floor((h * 60 + m + minute) * 60 + 1e-6) : Math.round(h * 60 + m + minute) * 60;
  const two = (n) => String(n).padStart(2, "0");
  const text = `${two(Math.floor(total / 3600) % 24)}:${two(Math.floor(total / 60) % 60)}`;
  return seconds ? `${text}:${two(total % 60)}` : text;
}
