local cjson = require "cjson.safe"

local Handler = { PRIORITY = 20, VERSION = "1.0.0" }
local KEEP = 1000

function Handler:access(conf)
  if conf.action == "record" then return end
  local dict = ngx.shared.member_stats
  if conf.action == "reset" then
    dict:flush_all()
    return kong.response.exit(200, { ok = true })
  end
  local out = {}
  for _, key in ipairs(dict:get_keys(0)) do
    local name = key:match("^n:(.+)$")
    if name then
      local latencies = {}
      local raw = dict:get("l:" .. name) or ""
      for v in raw:gmatch("[^,]+") do latencies[#latencies + 1] = tonumber(v) end
      out[name] = {
        count = dict:get(key) or 0,
        errors = dict:get("e:" .. name) or 0,
        conversions = dict:get("c:" .. name) or 0,
        latencies = setmetatable(latencies, cjson.array_mt),
      }
    end
  end
  return kong.response.exit(200, cjson.encode(out), { ["content-type"] = "application/json" })
end

function Handler:log(conf)
  if conf.action ~= "record" then return end
  local route = kong.router.get_route()
  if not route then return end
  local dict = ngx.shared.member_stats
  local name = route.name .. "|" .. (kong.ctx.shared.variant or "-")
  local n = dict:incr("n:" .. name, 1, 0)
  if kong.response.get_status() >= 500 then dict:incr("e:" .. name, 1, 0) end
  if kong.service.response.get_header("x-conversion") == "1" then dict:incr("c:" .. name, 1, 0) end
  if n and n <= KEEP then
    local ms = math.floor((tonumber(ngx.var.request_time) or 0) * 1000 + 0.5)
    dict:set("l:" .. name, (dict:get("l:" .. name) or "") .. ms .. ",")
  end
end

return Handler
