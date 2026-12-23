import { gql } from '../api'

const answer = (status: number, body: unknown) => {
  globalThis.fetch = jest.fn().mockResolvedValue({
    ok: status < 400,
    status,
    json: () => (body === undefined ? Promise.reject(new Error('not json')) : Promise.resolve(body)),
  })
}

test('returns data', async () => {
  answer(200, { data: { ok: 1 } })
  await expect(gql('{ ok }')).resolves.toEqual({ ok: 1 })
})

test('shows the GraphQL message, and a plain one when the reply is not JSON', async () => {
  answer(400, { errors: [{ message: 'A note needs 1 to 200 characters.' }] })
  await expect(gql('q')).rejects.toThrow('A note needs')
  answer(503, undefined)
  await expect(gql('q')).rejects.toThrow('The server answered 503')
})
