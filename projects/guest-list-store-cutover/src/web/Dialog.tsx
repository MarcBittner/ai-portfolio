import { useEffect, useRef } from "react";
import type { ReactNode } from "react";

export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { ref.current?.showModal(); }, []);
  return (
    <dialog ref={ref} aria-label={title} onClose={onClose} onClick={(e) => { if (e.target === ref.current) ref.current.close(); }}>
      <div className="sheet">
        <div className="sheet-head"><h2>{title}</h2><button onClick={() => ref.current?.close()}>Close</button></div>
        {children}
      </div>
    </dialog>
  );
}
