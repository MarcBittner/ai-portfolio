import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../src/api'

const reply = (status: number, body: object) => new Response(JSON.stringify(body), { status })

describe('api', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('renews a stale CSRF token and repeats the request once', async () => {
    const fetch = vi.fn()
      .mockResolvedValueOnce(reply(419, {}))
      .mockResolvedValueOnce(reply(200, { csrf: 'fresh' }))
      .mockResolvedValueOnce(reply(200, { ok: true }))
    vi.stubGlobal('fetch', fetch)

    await expect(api('register', 'POST', {})).resolves.toEqual({ ok: true })
    expect(fetch.mock.calls[2][1].headers['X-CSRF-TOKEN']).toBe('fresh')
  })
})

describe('api ordering', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('does not start a request until the one before it has answered', async () => {
    let answer = (_: Response) => {}
    const fetch = vi.fn().mockReturnValueOnce(new Promise<Response>((r) => (answer = r))).mockResolvedValue(reply(200, {}))
    vi.stubGlobal('fetch', fetch)

    const first = api('logout', 'POST')
    const second = api('articles')
    await Promise.resolve()
    expect(fetch).toHaveBeenCalledTimes(1)
    answer(reply(200, {}))
    await Promise.all([first, second])
    expect(fetch).toHaveBeenCalledTimes(2)
  })
})
