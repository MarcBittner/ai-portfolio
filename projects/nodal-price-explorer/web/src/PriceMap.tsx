import type { NodePrice } from "./api";
import { heat, money } from "./format";

export default function PriceMap(props: {
  nodes: NodePrice[]; layer: "lmp" | "congestion" | "gap"; selected: string; onSelect: (code: string) => void;
}) {
  const full = props.layer === "lmp" ? 200 : 100;
  return (
    <svg viewBox="0 -4 100 108" className="map" role="group" aria-label="Price map">
      {["North", "West", "Coast", "South"].map((zone) => {
        const hub = props.nodes.find((n) => n.zone === zone && n.kind === "hub");
        if (!hub) return null;
        return (
          <g key={zone}>
            {props.nodes.filter((n) => n.zone === zone).map((n) => (
              <line key={n.code} x1={hub.x} y1={hub.y} x2={n.x} y2={n.y} />
            ))}
            <text x={hub.x} y={hub.y < 30 ? -0.5 : hub.y + 21}>{zone}</text>
          </g>
        );
      })}
      {props.nodes.map((n) => (
        <circle
          key={n.code} cx={n.x} cy={n.y} r={n.kind === "hub" ? 3.6 : 2.3} fill={heat(n[props.layer], full)}
          className={n.code === props.selected ? "picked" : ""} tabIndex={0} role="button" aria-label={n.code}
          onClick={() => props.onSelect(n.code)} onKeyDown={(e) => e.key === "Enter" && props.onSelect(n.code)}
        >
          <title>{`${n.code} ${money(n[props.layer])}`}</title>
        </circle>
      ))}
    </svg>
  );
}
