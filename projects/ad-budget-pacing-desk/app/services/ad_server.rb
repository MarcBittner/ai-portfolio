module AdServer
  Decision = Data.define(:viewer, :hour, :campaign, :event_id, :skipped)

  REASONS = {
    "frequency_cap" => "this viewer has reached the frequency cap",
    "daily_budget" => "the daily budget is used up",
    "pacing" => "spend is ahead of pace for this hour",
    "paused" => "the campaign is paused"
  }.freeze

  module_function

  def decide(viewer:, hour:)
    skipped = []
    Campaign.order(price_micros: :desc, id: :asc).each do |campaign|
      result = campaign.paused ? "paused" : Counters.reserve(campaign, viewer, hour)
      return Decision.new(viewer, hour, campaign, SecureRandom.uuid, skipped) if result == "ok"

      skipped << [campaign, result]
    end
    Decision.new(viewer, hour, nil, nil, skipped)
  end

  # Returns true the first time an event id is seen. A retried beacon bills nothing.
  def record_impression(campaign:, viewer:, event_id:)
    Impression.insert_all(
      [{ event_id:, campaign_id: campaign.id, viewer:, price_micros: campaign.price_micros, created_at: Time.current }],
      unique_by: :event_id, returning: %w[id]
    ).rows.any?
  end
end
