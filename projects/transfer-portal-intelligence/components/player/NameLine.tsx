"use client";
import { useEffect, useRef, useState } from "react";

/** A thin line that keeps his name on the screen once the head of the page is out of view. */
export function NameLine({ name, rest }: { name: string; rest: string }) {
  const [out, setOut] = useState(false);
  const line = useRef<HTMLDivElement>(null);
  // The head of the page is one or two rows high, so the line hangs under what is really there.
  const [top, setTop] = useState<number>();
  useEffect(() => {
    const head = document.querySelector("header");
    if (!head) return;
    const ro = new ResizeObserver(() => setTop(head.offsetHeight - 1));
    ro.observe(head);
    return () => ro.disconnect();
  }, []);
  useEffect(() => {
    const h = line.current?.parentElement?.querySelector("h1");
    if (!h) return;
    // The entry comes at the moment his name slips under the head of the page, so it is measured against that edge and not against the window.
    const edge = document.querySelector("header")?.offsetHeight ?? 60;
    const io = new IntersectionObserver(([e]) => setOut(!e.isIntersecting && e.boundingClientRect.top < edge), { rootMargin: `-${edge}px 0px 0px 0px` });
    io.observe(h);
    return () => io.disconnect();
  }, [name]);
  return (
    <div ref={line} style={top === undefined ? undefined : { top }} className="sticky top-[110px] lg:top-[58px] z-20 -mb-4 h-0" aria-hidden={!out}>
      <p className={`-mx-1 !max-w-none truncate rounded-b-md border border-t-0 border-line bg-card px-4 py-1.5 text-[14px] shadow-card transition-opacity ${out ? "opacity-100" : "pointer-events-none opacity-0"}`}><b>{name}</b> <span className="text-muted">{rest}</span></p>
    </div>
  );
}
