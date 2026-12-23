import { fileURLToPath } from 'node:url'
import { createApp } from './app.js'

const dist = fileURLToPath(new URL('../dist', import.meta.url))
const port = Number(process.env.PORT) || 8080
createApp(dist).listen(port, '0.0.0.0', () => console.log(`listening on ${port}`))
process.on('SIGTERM', () => process.exit(0))
