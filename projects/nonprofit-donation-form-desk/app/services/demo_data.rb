# Deterministic, fictional data for a made-up food bank.
module DemoData
  CAMPAIGNS = [
    ["Winter meals", "winter-meals", "Keep the evening meal line open through March.", 6_000_000],
    ["School pantry", "school-pantry", "Stock weekend bags at twelve schools.", 2_500_000],
    ["Cold storage", "cold-storage", "Replace a failing walk-in cooler.", 1_800_000]
  ].freeze
  FIRST = %w[Ada Bruno Chen Dalia Emeka Farah Gus Hana Ivo Jun Kira Luis Mara Nils Omar Pia Quin Rosa Sam Tova].freeze
  LAST = %w[Alder Birch Cedar Dune Elm Fern Grove Heath Isle Juniper Kestrel Linden Moss Nettle Oak].freeze

  def self.reset!(supporters: 300)
    rng = Random.new(42)
    Donation.transaction do
      [Donation, RecurringPlan, Supporter, Campaign].each(&:delete_all)
      campaigns = CAMPAIGNS.map do |name, slug, appeal, goal|
        Campaign.create!(name:, slug:, appeal:, goal_cents: goal, suggested_cents: [1500, 3500, 7500, 15_000])
      end
      ids = Supporter.insert_all!(Array.new(supporters) { |i|
        first, last = FIRST[i % FIRST.size], LAST[(i / FIRST.size) % LAST.size]
        { name: "#{first} #{last}", email: "#{first}.#{last}.#{i}@example.org".downcase }
      }, returning: %w[id]).rows.flatten
      Donation.insert_all!(ids.flat_map { |id|
        Array.new(rng.rand(1..9)) do |n|
          amount = [1500, 3500, 7500, 15_000].sample(random: rng)
          { campaign_id: campaigns.sample(random: rng).id, supporter_id: id, amount_cents: amount, fee_cents: 0,
            total_cents: amount, status: rng.rand < 0.94 ? "succeeded" : "declined",
            idempotency_key: "seed-#{id}-#{n}-0000000000", request_digest: "seed",
            created_at: Time.current - rng.rand(1..300).days }
        end
      })
    end
  end
end
