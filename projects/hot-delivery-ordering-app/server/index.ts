import { join } from 'node:path'
import { app } from './app.ts'

const port = Number(process.env.PORT) || 8080
app(join(import.meta.dirname, '..', 'dist')).listen(port, () => console.log(`listening on ${port}`))
