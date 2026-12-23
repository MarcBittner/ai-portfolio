-- One script, so the checks and the reservation cannot interleave with another request.
-- KEYS: idem, account, entitlements, product, team, rate window, usage stream
-- ARGV: account id, request id, team, product id, quantity
local seen = redis.call('GET', KEYS[1])
if seen then return {'duplicate', seen} end
local product = redis.call('HMGET', KEYS[4], 'unit_size', 'price', 'increment', 'minimum')
if not product[1] then return {'unknown_product', ''} end
if redis.call('SISMEMBER', KEYS[3], ARGV[4]) == 0 then return {'not_entitled', ''} end
local acct = redis.call('HMGET', KEYS[2], 'budget', 'spent', 'rate', 'discount')
local hits = redis.call('INCR', KEYS[6])
if hits == 1 then redis.call('EXPIRE', KEYS[6], 2) end
if hits > tonumber(acct[3]) then return {'rate_limited', ''} end
local unit_size, price = tonumber(product[1]), tonumber(product[2])
local increment, minimum = tonumber(product[3]), tonumber(product[4])
local quantity = tonumber(ARGV[5])
local billed = math.max(minimum, math.ceil(quantity / increment) * increment)
local amount = math.floor((billed * price * (100 - tonumber(acct[4])) + unit_size * 50) / (unit_size * 100))
if tonumber(acct[2]) + amount > tonumber(acct[1]) then return {'insufficient_balance', ''} end
local team = redis.call('HMGET', KEYS[5], 'cap', 'spent')
if not team[1] then return {'unknown_team', ''} end
if tonumber(team[2]) + amount > tonumber(team[1]) then return {'team_cap', ''} end
redis.call('HINCRBY', KEYS[2], 'spent', amount)
redis.call('HINCRBY', KEYS[5], 'spent', amount)
redis.call('XADD', KEYS[7], 'MAXLEN', '~', 5000, '*', 'account_id', ARGV[1], 'request_id', ARGV[2],
  'team', ARGV[3], 'product_id', ARGV[4], 'quantity', quantity, 'billed_quantity', billed, 'amount_micros', amount)
local result = string.format('%d:%d', billed, amount)
redis.call('SET', KEYS[1], result, 'EX', 86400)
return {'allowed', result}
