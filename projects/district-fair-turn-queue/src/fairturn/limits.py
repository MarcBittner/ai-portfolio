"""Each district's share of the web door. Over it, the sender is asked to come back."""

import time

from .queues import redis

SHARE_PER_SECOND = 20
BURST = 20
BUSY = "Busy, your place is kept, trying again"
RETRY_AFTER_SECONDS = 1

_TAKE = """
local tokens, stamp = unpack(redis.call('HMGET', KEYS[1], 'tokens', 'stamp'))
local now, rate, burst = tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3])
tokens = math.min(burst, (tonumber(tokens) or burst) + (now - (tonumber(stamp) or now)) * rate)
local allowed = 0
if tokens >= 1 then tokens = tokens - 1; allowed = 1 end
redis.call('HSET', KEYS[1], 'tokens', tokens, 'stamp', now)
redis.call('EXPIRE', KEYS[1], 120)
return allowed
"""


def take(run, district):
    return bool(redis().eval(_TAKE, 1, f"share:{run}:{district}", time.time(), SHARE_PER_SECOND, BURST))
