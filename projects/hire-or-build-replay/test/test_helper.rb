ENV["RAILS_ENV"] ||= "test"
require "fileutils"
FileUtils.mkdir_p(File.expand_path("../tmp", __dir__))
require_relative "../config/environment"
require "rails/test_help"

ActiveRecord::Schema.verbose = false
load Rails.root.join("db/schema.rb")
load Rails.root.join("db/seeds.rb")

module Hand
  # A refund case the rule gets right unless a fact is changed.
  def refund(week: 1, minutes: 12, message: "Please refund my plan.", outcome: "refund", **facts)
    base = { "amount" => 49.0, "days_since_charge" => 3, "sends_since_charge" => 0,
             "dispute_open" => false, "already_refunded" => false, "plan_changed" => false }
    { team: "support", week:, kind: "Refund request", minutes:, message:, outcome:, facts: base.merge(facts.transform_keys(&:to_s)) }
  end

  def other(week: 1, minutes: 30, kind: "Domain setup")
    { team: "support", week:, kind:, minutes:, message: nil, outcome: nil, facts: nil }
  end

  def settings(**changes)
    Settings.parse(Ask.find("support"), changes.transform_keys(&:to_s))
  end

  # opened: true opens the kept weeks with the rule as it stands.
  def evaluate(rows, opened: nil, **changes)
    WorkItem.with_log(rows) { Evaluation.new(Ask.find("support"), settings(**changes), opened:).to_h }
  end
end
