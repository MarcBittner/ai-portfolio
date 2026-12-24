import type { Area, Program, Vehicle } from "../shared/types";
import { choose, useAppDispatch, useAppSelector } from "../client/store";

export function Pickers({ vehicles, areas, programs }: { vehicles: Vehicle[]; areas: Area[]; programs?: Program[] }) {
  const dispatch = useAppDispatch();
  const sel = useAppSelector((s) => s.selection);
  return (
    <div className="pickers">
      <label>Vehicle
        <select value={sel.vehicleId} onChange={(e) => dispatch(choose({ vehicleId: e.target.value }))}>
          {vehicles.map((v) => <option key={v.id} value={v.id}>{v.name} · {v.trim}</option>)}
        </select>
      </label>
      <label>Area
        <select value={sel.areaId} onChange={(e) => dispatch(choose({ areaId: e.target.value }))}>
          {areas.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
        </select>
      </label>
      {programs && (
        <label>Buying program
          <select value={sel.programId} onChange={(e) => dispatch(choose({ programId: e.target.value }))}>
            {programs.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </label>
      )}
    </div>
  );
}
