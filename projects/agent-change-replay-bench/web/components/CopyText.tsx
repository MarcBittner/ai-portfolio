import { useEffect, useRef, useState } from 'react';

export function CopyText({ label, text }: { label: string; text: string }) {
  const [said, setSaid] = useState('');
  const box = useRef<HTMLPreElement>(null);
  useEffect(() => setSaid(''), [text]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setSaid('Copied');
    } catch {
      if (box.current) getSelection()?.selectAllChildren(box.current);
      setSaid('Selected. Press Ctrl+C or Cmd+C to copy.');
    }
  };
  return (
    <div className="copy">
      <pre ref={box}>{text}</pre>
      <button type="button" onClick={copy}>{label}</button> <span role="status">{said}</span>
    </div>
  );
}
