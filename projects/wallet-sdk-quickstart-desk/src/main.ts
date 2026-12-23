import { app } from './app'

const port = Number(process.env.PORT ?? 8080)
app.listen(port, '0.0.0.0', (error?: Error) => {
  if (error) throw error
  console.log(`listening on ${port}`)
})
