import { writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'

// A still video of one Code 128 label, fed to Chromium as its camera.
export default function () {
  const JsBarcode = createRequire(import.meta.url)('jsbarcode')
  const out: { encodings?: { data: string }[] } = {}
  JsBarcode(out, 'PC-900100', { format: 'CODE128' })
  const bars = out.encodings!.map((e) => e.data).join('')
  const [width, height, unit] = [640, 480, 4]
  const y = Buffer.alloc(width * height, 235)
  const left = Math.floor((width - bars.length * unit) / 2)
  for (let row = 140; row < 340; row++)
    for (let i = 0; i < bars.length; i++) if (bars[i] === '1') y.fill(16, row * width + left + i * unit, row * width + left + (i + 1) * unit)
  const frame = Buffer.concat([Buffer.from('FRAME\n'), y, Buffer.alloc((width * height) / 2, 128)])
  writeFileSync('/tmp/card-barcode.y4m', Buffer.concat([Buffer.from(`YUV4MPEG2 W${width} H${height} F10:1 Ip A1:1 C420\n`), ...Array(10).fill(frame)]))
}
