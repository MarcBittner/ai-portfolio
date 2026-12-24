import { LOOK, MEANING } from '../lib/look';
import type { Cell, MapView, State } from '../lib/api';

export function MapTable({ state, map, open, onOpen }: { state: State; map: MapView; open: Cell | null; onOpen: (cell: Cell) => void }) {
  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[1180px] table-fixed border-separate border-spacing-1 text-xs">
          <thead>
            <tr>
              <th className="sticky left-0 z-10 w-28 bg-white text-left align-bottom font-semibold">Step</th>
              {state.kinds.map((k) => (
                <th key={k} scope="col" className="px-0.5 pb-1 text-left align-bottom text-[11px] font-medium leading-tight text-stone-600">
                  {k}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {state.rows.map((row) => (
              <tr key={row.id}>
                <th scope="row" className="sticky left-0 z-10 bg-white pr-1 text-left font-semibold leading-tight">
                  {row.title}
                </th>
                {state.kinds.map((kind) => {
                  const cell = map.cells.find((c) => c.row === row.id && c.kind === kind);
                  if (!cell) return <td key={kind} className="rounded bg-stone-50" />;
                  const isOpen = open?.row === row.id && open.kind === kind;
                  return (
                    <td key={kind} className="p-0">
                      <button
                        className={`h-12 w-full rounded border px-0.5 leading-tight font-semibold ${LOOK[cell.verdict]} ${isOpen ? 'ring-2 ring-stone-900 ring-offset-1' : ''}`}
                        aria-label={`${row.title}, ${kind}: ${cell.verdict}. ${cell.cases.length} places. Open`}
                        onClick={() => onOpen(cell)}
                      >
                        {cell.verdict}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-stone-600">
        {(Object.keys(LOOK) as (keyof typeof LOOK)[]).map((v) => (
          <li key={v} className="flex items-center gap-1.5">
            <span className={`rounded border px-1.5 py-0.5 font-semibold ${LOOK[v]}`}>{v}</span> {MEANING[v]}
          </li>
        ))}
        <li>Empty: this cannot happen here. A cell shows the worst of its places.</li>
      </ul>
    </div>
  );
}
