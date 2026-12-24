import { readdirSync, readFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'

// What a slow phone has to fetch before the page works, compressed.
const BUDGET_KB = 90
const dir = new URL('../dist/assets/', import.meta.url)
const kb = readdirSync(dir).reduce((n, f) => n + gzipSync(readFileSync(new URL(f, dir))).length, 0) / 1024
console.log(`Scripts and styles: ${kb.toFixed(1)} KB compressed, limit ${BUDGET_KB} KB.`)
if (kb > BUDGET_KB) process.exit(1)
