module PavedRoad
  # Five items every service owner can read and close without an SRE in the room.
  module Standard
    Item = Struct.new(:key, :label, :fix, :check)

    ITEMS = [
      Item.new(:slo, "SLO met over 30 days", "Spend the next sprint on the largest error cause.",
               ->(s) { Slo.status(Telemetry.for(s), s.target).budget_left >= 0 }),
      Item.new(:alerts, "Pages on burn rate, not on a fixed threshold", "Download the generated rules and replace the threshold alert.",
               ->(s) { s.burn_alerts }),
      Item.new(:queue, "Queue latency target on background jobs", "Add the Sidekiq middleware and alert on queue latency.",
               ->(s) { !s.jobs? || s.burn_alerts }),
      Item.new(:runbook, "Runbook linked from the alert", "Write one page: what it means, first three checks, who to call.",
               ->(s) { s.runbook }),
      Item.new(:on_call, "Named owner on call", "Add the team to the on-call rota.",
               ->(s) { s.on_call })
    ].freeze

    def self.results(service)
      ITEMS.map { |i| [i, i.check.call(service)] }
    end

    def self.score(service) = results(service).count { |_, ok| ok }

    def self.adoption
      Catalog.teams.map do |team|
        services = Catalog::SERVICES.select { |s| s.team == team }
        [team, services, ITEMS.map { |i| services.count { |s| i.check.call(s) } }]
      end
    end
  end
end
