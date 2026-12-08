# Started by hand with `ruby script/webhook_daemon.rb &` after each deploy.
Process.daemon
File.write("tmp/pids/webhooks.pid", Process.pid)
logger = Logger.new("log/webhooks.log")
$seen = {}

loop do
  WebhookEvent.pending.limit(100).each do |event|
    next if $seen[event.id]

    Net::HTTP.post(URI(event.url), event.payload)
    $seen[event.id] = true
    logger.info("sent #{event.id}")
  end
  sleep 5
end
