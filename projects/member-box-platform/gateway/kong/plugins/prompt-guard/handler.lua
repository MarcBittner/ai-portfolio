local cjson = require "cjson.safe"

local Handler = { PRIORITY = 800, VERSION = "1.0.0" }

local function redact(text)
  local hits = 0
  local n
  text, n = text:gsub("[%w%._%%%+%-]+@[%w%-]+%.[%w%.%-]*%a", "[email]")
  hits = hits + n
  text = text:gsub("%d[%d %-]+%d", function(run)
    local digits = #(run:gsub("%D", ""))
    if digits >= 13 and digits <= 19 then hits = hits + 1 return "[card number]" end
    if digits >= 10 and digits <= 11 then hits = hits + 1 return "[phone]" end
    return run
  end)
  return text, hits
end

function Handler:access(conf)
  local body = cjson.decode(kong.request.get_raw_body() or "")
  if type(body) ~= "table" or type(body.prompt) ~= "string" then
    return kong.response.exit(400, { error = "Send JSON with a prompt string." })
  end
  if #body.prompt > conf.max_chars then
    return kong.response.exit(413, { error = "Prompt is over " .. conf.max_chars .. " characters." })
  end
  local clean, hits = redact(body.prompt)
  body.prompt = clean
  kong.service.request.set_raw_body(cjson.encode(body))
  kong.response.set_header("x-redactions", tostring(hits))
end

Handler.redact = redact

return Handler
