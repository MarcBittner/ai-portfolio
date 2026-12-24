require "sidekiq/api"

module EmbeddedWorker
  # Sidekiq runs inside the web process so the demo fits one small container.
  def self.start!
    Sidekiq.redis(&:flushdb)
    worker = Sidekiq.configure_embed do |config|
      config.queues = ["erp"]
      config.concurrency = 2
      config[:poll_interval_average] = 1
      config[:average_scheduled_poll_interval] = 1
      config.logger.level = Logger::FATAL
    end
    worker.run
    at_exit { worker.stop }
  end
end
