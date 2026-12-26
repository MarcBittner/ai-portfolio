/** Brings the opened clash to the top of the screen, once the page has drawn it. */
export function reveal(): void {
  requestAnimationFrame(() => {
    const top = document.querySelector(".clash.open")?.getBoundingClientRect().top;
    if (top === undefined || (top >= 0 && top < innerHeight / 3)) return;
    document.querySelector(".clash.open")!.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth", block: "start" });
  });
}
