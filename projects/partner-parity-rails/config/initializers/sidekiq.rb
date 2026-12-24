# Workers run inside the web process, so one small container holds the whole demo.
if ENV["EMBED_SIDEKIQ"] == "1"
  Rails.application.config.after_initialize do
    embed = Sidekiq.configure_embed do |config|
      config.queues = ["default"]
      config.concurrency = 2
      config[:average_scheduled_poll_interval] = 1
    end
    embed.run
    at_exit { embed.stop }
  end
end
