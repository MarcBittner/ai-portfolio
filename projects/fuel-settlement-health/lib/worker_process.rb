require "sidekiq/api"

module WorkerProcess
  class RecordFailures
    def call(job, _item, _queue)
      yield
    rescue StandardError => e
      ActiveRecord::Base.connection_pool.with_connection { JobFailure.record!(job.class.name, e) }
      raise
    end
  end

  # Sidekiq runs inside the web process so the demo fits one small container.
  def self.start!
    Sidekiq.redis(&:flushdb)
    embedded = Sidekiq.configure_embed do |config|
      config.queues = ["settlement"]
      config.concurrency = 2
      config[:poll_interval_average] = 1
      config[:average_scheduled_poll_interval] = 1
      config.server_middleware { |chain| chain.add RecordFailures }
      config.logger.level = Logger::ERROR
    end
    embedded.run
    at_exit { embedded.stop }
  end
end
