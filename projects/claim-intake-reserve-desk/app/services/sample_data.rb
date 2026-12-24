# Every person, policy and address here is invented.
module SampleData
  MODELS = [Event, Payment, Diary, LossReport, Claim, Adjuster, Policy].freeze

  POLICIES = [
    ["HO-10231", "Priya Natarajan", "TX", "water,fire,wind,theft", 1_000, 250_000],
    ["HO-10488", "Marcus Webb", "OH", "water,fire,wind", 2_500, 180_000],
    ["HO-11002", "Elena Ruiz", "FL", "fire,wind,theft", 5_000, 320_000],
    ["HO-11375", "Dana Okafor", "GA", "water,fire,wind,theft", 1_000, 210_000],
    ["CP-20119", "Harbor Street Bakery", "OH", "water,fire,theft", 2_500, 500_000],
    ["CP-20544", "Juniper Dental Studio", "TX", "water,fire,wind,theft", 5_000, 750_000],
    ["HO-12810", "Sam Whitfield", "NC", "water,fire,wind", 1_000, 195_000],
    ["CP-21007", "Ridgeline Auto Parts", "GA", "fire,wind,theft", 10_000, 900_000]
  ].freeze

  ADJUSTERS = [
    ["Noor Haddad", "TX,OH,GA", 10_000, false],
    ["Ben Castellano", "OH,FL,NC", 7_500, false],
    ["Tess Lindqvist", "TX,FL,GA,NC", 15_000, false],
    ["Ray Obuya (supervisor)", "TX,OH,FL,GA,NC", 100_000, true],
    ["Mei Alvarez (supervisor)", "TX,OH,FL,GA,NC", 100_000, true]
  ].freeze

  # [channel, policy, days before today, cause, estimate]
  REPORTS = [
    ["web form", "HO-10231", 2, "Burst pipe under the kitchen sink", "18,400"],
    ["email", "CP-20119", 4, "Smoke damage from an oven fire", "42,750"],
    ["phone notes", "HO-11375", 1, "Hail damage to the roof", "12,900"],
    ["web form", "CP-20544", 3, "Water leak from the unit upstairs", "27,300"],
    ["email", "HO-12810", 6, "Wind tore off siding", "8,650"],
    ["web form", "HO-11002", 5, "Theft of electronics after a break-in", "14,200"],
    ["phone notes", "HO-10488", 2, "Storm took down a tree onto the garage", "23,800"],
    ["email", "CP-21007", 8, "Stolen catalytic converters from stock", "31,500"],
    ["email", "HO-10321", 3, "Water damage in the basement from a leak", "9,400"],
    ["web form", "HO-10231", 2, "Pipe leak, second report from the plumber", "18,900"],
    ["email", "HO-11002", 4, "Flood water came in through the front door", "36,000"],
    ["phone notes", "HO-10488", 500, "Smoke damage in the attic", "7,200"]
  ].freeze

  def self.load!(today: Date.current)
    ApplicationRecord.transaction do
      MODELS.each(&:delete_all)
      db = ApplicationRecord.connection
      db.execute("DELETE FROM sqlite_sequence") if db.select_value("SELECT 1 FROM sqlite_master WHERE name = 'sqlite_sequence'")
      POLICIES.each do |number, holder, state, perils, deductible, limit|
        Policy.create!(number:, holder:, state:, perils:, effective_on: today - 200, expires_on: today + 165,
                       deductible_cents: deductible * 100, limit_cents: limit * 100)
      end
      ADJUSTERS.each do |name, licensed_states, authority, supervisor|
        Adjuster.create!(name:, licensed_states:, authority_cents: authority * 100, supervisor:)
      end
      REPORTS.each do |channel, policy, ago, cause, estimate|
        LossReport.create!(channel:, body: "Policy: #{policy}\nDate of loss: #{today - ago}\nCause: #{cause}\nEstimate: $#{estimate}\n")
      end
    end
  end
end
