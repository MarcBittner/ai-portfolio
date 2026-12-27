import { useEffect, useState } from "react";

export function Copy({ text, label, main = false }: { text: string; label: string; main?: boolean }) {
  const [said, setSaid] = useState("");
  useEffect(() => setSaid(""), [text]);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setSaid("Copied");
    } catch {
      setSaid("The browser did not allow copying. Select the text and copy it by hand.");
    }
  }
  return <span className="copy"><button className={main ? "main" : ""} onClick={copy}>{label}</button> <span role="status">{said}</span></span>;
}
