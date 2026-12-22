local Handler = { PRIORITY = 900, VERSION = "1.0.0" }

function Handler:access(conf)
  local member = kong.request.get_header("x-member-id") or "anonymous"
  local slot = ngx.crc32_short(conf.experiment .. ":" .. member) % 100
  local variant = slot < conf.percent_b and "B" or "A"
  -- set_header overwrites anything the client sent, so a caller cannot pick its own group
  kong.service.request.set_header("x-experiment-variant", variant)
  kong.ctx.shared.variant = variant
  kong.response.set_header("x-experiment", conf.experiment .. "=" .. variant)
end

return Handler
