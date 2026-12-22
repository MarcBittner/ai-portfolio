import { useState } from "react";
import type { Locale } from "./core/contract";
import { Handoff } from "./Handoff";
import { Reader } from "./Reader";
import { Release } from "./Release";
import { useChapter } from "./useChapter";

export function App() {
  const [mode, setMode] = useState("healthy");
  const [page, setPage] = useState(3);
  const [lang, setLang] = useState<Locale>("en");
  const [load, retry] = useChapter(mode);
  const pages = load.state === "ready" ? load.chapter.pages.length : 5;
  return (
    <main>
      <header>
        <h1>A reader switches from laptop to phone. Do they keep their place?</h1>
        <p>A manga reader for the web, the hand-over to iOS and Android apps built by a partner team, and what is safe to release. All data is invented.</p>
      </header>
      <div className="grid">
        <Reader {...{ load, retry, mode, setMode, page, setPage, lang, setLang }} />
        <Handoff web={{ chapter: 12, page, lang }} pages={pages} />
        <Release />
      </div>
    </main>
  );
}
