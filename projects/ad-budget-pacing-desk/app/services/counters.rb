# Live spend and frequency counters in Redis. Postgres stays the record of what was billed.
module Counters
  # One script, so no other request can run between the checks and the increments.
  RESERVE = <<~LUA.freeze
    local seen = tonumber(redis.call('GET', KEYS[2]) or '0')
    if seen >= tonumber(ARGV[3]) then return 'frequency_cap' end
    local spent = tonumber(redis.call('GET', KEYS[1]) or '0')
    local next_spend = spent + tonumber(ARGV[1])
    if next_spend > tonumber(ARGV[4]) then return 'daily_budget' end
    if next_spend > tonumber(ARGV[2]) then return 'pacing' end
    redis.call('INCRBY', KEYS[1], ARGV[1])
    redis.call('INCR', KEYS[2])
    return 'ok'
  LUA

  module_function

  def spend_key(campaign_id) = "spend:#{campaign_id}"
  def seen_key(campaign_id, viewer) = "seen:#{campaign_id}:#{viewer}"

  def reserve(campaign, viewer, hour)
    REDIS.eval(RESERVE,
      keys: [spend_key(campaign.id), seen_key(campaign.id, viewer)],
      argv: [campaign.price_micros, campaign.allowed_micros(hour), campaign.frequency_cap, campaign.daily_budget_micros])
  end

  def spend(ids)
    return {} if ids.empty?

    ids.zip(REDIS.mget(*ids.map { |id| spend_key(id) })).to_h.transform_values(&:to_i)
  end

  def clear
    %w[spend:* seen:*].each do |pattern|
      REDIS.scan_each(match: pattern).each_slice(500) { |keys| REDIS.del(*keys) }
    end
  end

  # Spend and views come back from stored impressions. A reservation whose ad was never
  # shown is not billed, so it is rightly dropped here.
  def rebuild
    clear
    spend = Impression.group(:campaign_id).sum(:price_micros)
    seen = Impression.group(:campaign_id, :viewer).count
    REDIS.pipelined do |p|
      spend.each { |id, micros| p.set(spend_key(id), micros.to_i) }
      seen.each { |(id, viewer), n| p.set(seen_key(id, viewer), n) }
    end
  end
end
