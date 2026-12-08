# Synthetic workloads of a fictional payments monolith.
module Workloads
  Workload = Struct.new(:key, :title, :runs_today, :shape, :source, keyword_init: true)

  LIST = [
    ["ach_originator", "ACH origination batch", "crontab on one EC2 host", :batch],
    ["webhook_daemon", "Webhook delivery daemon", "hand-started background process", :daemon],
    ["settlement_worker", "Settlement worker", "Sidekiq on the web hosts", :worker],
    ["schedule", "Scheduled tasks file", "whenever + host crontab", :batch],
    ["rate_limiter", "Rate limiter middleware", "inside every Puma process", :web],
    ["reminder_job", "Reminder job (already well behaved)", "Sidekiq on the web hosts", :worker]
  ].freeze

  def self.all
    LIST.map { |key, title, runs, shape| Workload.new(key:, title:, runs_today: runs, shape:, source: Rails.root.join("samples/#{key}.rb").read) }
  end

  def self.find(key) = all.find { |w| w.key == key }
end
