require "json"
require "webrick"
require_relative "lib/rating"

MAX_ROWS = 5_000

host, port = ENV.fetch("RATING_ADDR", "127.0.0.1:9393").split(":")
server = WEBrick::HTTPServer.new(BindAddress: host, Port: Integer(port), AccessLog: [],
                                 Logger: WEBrick::Log.new($stderr, WEBrick::Log::WARN))

reply = lambda do |res, status, body|
  res.status = status
  res["Content-Type"] = "application/json"
  res.body = JSON.generate(body)
end

server.mount_proc("/health") { |_req, res| reply.call(res, 200, { "status" => "ok", "version" => Rating::VERSION }) }

server.mount_proc("/v1/ratings") do |req, res|
  next reply.call(res, 405, { "error" => "use POST" }) unless req.request_method == "POST"

  request = JSON.parse(req.body.to_s)
  rows = request.is_a?(Hash) ? request["invoices"] : nil
  if !rows.is_a?(Array) || !rows.all?(Hash)
    reply.call(res, 422, { "error" => "send {\"invoices\": [...]}" })
  elsif rows.size > MAX_ROWS
    reply.call(res, 422, { "error" => "at most #{MAX_ROWS} invoices in one request" })
  else
    reply.call(res, 200, Rating.answer(request))
  end
rescue JSON::ParserError
  reply.call(res, 422, { "error" => "the body is not JSON" })
end

# The parent process holds the other end of stdin. When it goes, so does this service.
Thread.new do
  $stdin.read
  server.shutdown
end
%w[INT TERM].each { |signal| trap(signal) { server.shutdown } }
server.start
