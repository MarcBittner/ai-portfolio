import Plotly from 'plotly.js-basic-dist-min'
import { useEffect, useRef } from 'react'

interface Props {
  data: Partial<Plotly.PlotData>[]
  layout: Partial<Plotly.Layout>
  label: string
  onRelayout?: (event: Record<string, unknown>) => void
  onPick?: (trace: string, x: number) => void
}

type PlotNode = HTMLDivElement & {
  on: (name: string, fn: (e: any) => void) => void
  removeAllListeners: (name: string) => void
}

export default function Plot({ data, layout, label, onRelayout, onPick }: Props) {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const node = ref.current as PlotNode
    void Plotly.react(node, data as Plotly.Data[], {
      margin: { l: 52, r: 12, t: 8, b: 40 },
      legend: { orientation: 'h', y: 1.12 },
      font: { family: 'system-ui, sans-serif', size: 12 },
      ...layout,
    }, { responsive: true, displayModeBar: false }).then(() => {
      node.removeAllListeners('plotly_relayout')
      node.removeAllListeners('plotly_click')
      if (onRelayout) node.on('plotly_relayout', onRelayout)
      if (onPick) node.on('plotly_click', (e) => onPick(e.points[0].data.name, Number(e.points[0].x)))
    })
  }, [data, layout, onRelayout, onPick])

  useEffect(() => {
    const node = ref.current!
    return () => Plotly.purge(node)
  }, [])

  return <div ref={ref} className="plot" role="img" aria-label={label} />
}
