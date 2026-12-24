import { useEffect, useRef } from "react";
import type { ReactNode } from "react";

export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    // The panel covers a phone's whole screen, so the browser's back button must close it and not leave the board.
    const back = () => ref.current?.close();
    ref.current?.showModal();
    window.history.pushState({ panel: true }, "");
    window.addEventListener("popstate", back);
    return () => {
      window.removeEventListener("popstate", back);
      if (window.history.state?.panel) window.history.back();
    };
  }, []);
  return (
    <dialog ref={ref} aria-label={title} onClose={onClose} onClick={(e) => { if (e.target === ref.current) ref.current.close(); }}>
      <div className="sheet">
        <div className="sheet-head"><h2>{title}</h2><button onClick={() => ref.current?.close()}>Close</button></div>
        {children}
      </div>
    </dialog>
  );
}
