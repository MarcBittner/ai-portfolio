module SampleData
  CAMPAIGNS = [
    # name, advertiser, daily budget $, price per impression $, cap, pacing, impressions already shown
    ["Winter boots video", "Northfield Outfitters", 60, 0.024, 3, "even", 1_300],
    ["Meal kit trial", "Saffron Box", 40, 0.020, 2, "even", 1_240],
    ["Streaming launch", "Lumen Channel", 30, 0.018, 4, "asap", 1_660],
    ["Commuter e-bike", "Tandem Works", 25, 0.015, 3, "even", 640],
    ["Tax help reminder", "Plainsum", 20, 0.010, 5, "even", 420]
  ].freeze

  module_function

  def load
    Campaign.transaction do
      Impression.connection.execute("TRUNCATE impressions, spend_totals, campaigns RESTART IDENTITY CASCADE")
      CAMPAIGNS.each do |name, advertiser, budget, price, cap, pacing, shown|
        campaign = Campaign.create!(name:, advertiser:, pacing:, frequency_cap: cap,
          daily_budget_micros: (budget * 1_000_000).round, price_micros: (price * 1_000_000).round)
        rows = Array.new(shown) do |i|
          { event_id: "seed-#{campaign.id}-#{i}", campaign_id: campaign.id, viewer: "v#{i}",
            price_micros: campaign.price_micros, created_at: Time.current }
        end
        rows.each_slice(1000) { |slice| Impression.insert_all!(slice) }
      end
    end
    RollupJob.new.perform
    Counters.rebuild
  end
end
