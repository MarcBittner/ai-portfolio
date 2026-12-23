import { useState } from "react";
import Commissioning from "./Commissioning";
import ShiftFloor from "./ShiftFloor";

export default function App() {
  const [tab, setTab] = useState<"floor" | "site">("floor");
  return (
    <main>
      <header>
        <h1>Wave release and sorter control</h1>
        <p>Will every wave make its truck? A warehouse execution and control screen over invented orders and a simulated conveyor.</p>
        <nav>
          <button aria-pressed={tab === "floor"} onClick={() => setTab("floor")}>Shift floor</button>
          <button aria-pressed={tab === "site"} onClick={() => setTab("site")}>Site commissioning</button>
        </nav>
      </header>
      {tab === "floor" ? <ShiftFloor /> : <Commissioning />}
    </main>
  );
}
