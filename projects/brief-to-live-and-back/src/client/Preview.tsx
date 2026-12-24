import { useEffect, useRef, useState } from "react";
import { type Look, LOOKS } from "../shared/types";
import type { Act } from "./App";
import type { Answer } from "./api";

const NAMES: Record<Look, string> = { ember: "Ember", paper: "Paper", signal: "Signal" };

export function Preview({ d, act }: { d: Answer; act: Act }) {
  const [wide, setWide] = useState(false);
  const frame = useRef<HTMLDivElement>(null);
  const [room, setRoom] = useState(360);
  const { idea, page } = d;
  const draft = idea.state === "draft";
  const width = wide ? 1240 : 390;
  const height = wide ? 860 : 760;
  useEffect(() => {
    const el = frame.current;
    if (!el) return;
    const watch = new ResizeObserver(() => setRoom(el.clientWidth - 14));
    watch.observe(el);
    return () => watch.disconnect();
  }, []);
  // New orders change what is left on the page. Reload it for that, but not under someone who is ordering in it.
  const live = useRef<HTMLIFrameElement>(null);
  useEffect(() => {
    const win = live.current?.contentWindow;
    if (draft || !win) return;
    const typing = win.document.activeElement?.closest("form");
    if (win.location.pathname === `/p/${idea.slug}` && !typing) win.location.reload();
  }, [draft, idea.slug, idea.sold]);
  const scale = Math.min(1, room / width);
  return (
    <aside id="page" aria-label="The page">
      <div className="bar">
        <div role="group" aria-label="Screen size">
          <button aria-pressed={!wide} onClick={() => setWide(false)}>Phone</button>
          <button aria-pressed={wide} onClick={() => setWide(true)}>Desktop</button>
        </div>
        {draft && (
          <div role="group" aria-label="Look">
            {LOOKS.map((l) => <button key={l} aria-pressed={idea.look === l} onClick={() => act("look", { look: l })}><i className={`swatch ${l}`} />{NAMES[l]}</button>)}
          </div>
        )}
      </div>
      <div ref={frame} className="space">
        <div className={`device ${wide ? "wide" : ""}`} style={{ width: width * scale, height: height * scale }}>
          {/* The frame shows what the server sends to visitors. It may post the form, but it may not run scripts. */}
          <iframe ref={live} title={draft ? "Preview of the page" : "The live page"} sandbox="allow-same-origin allow-forms" style={{ width, height, transform: `scale(${scale})` }}
            {...(draft ? { srcDoc: page.html.replace('action="/p/', 'inert action="/p/') } : { src: `/p/${idea.slug}`, key: idea.state })} />
        </div>
      </div>
      <p className="fine">
        {draft ? "This is the page itself, not a picture of it." : <a href={`/p/${idea.slug}`} target="_blank" rel="noreferrer">Open the page in a new tab</a>}{" "}
        {Math.round(page.bytes / 1000)} KB in {page.files} files with its fonts. No script, nothing from other sites.
      </p>
    </aside>
  );
}
