# Can this release go out at this minute without costing a batch its bank cutoff? Times are minutes after midnight ET.
module ReleaseGate
  Batch = Struct.new(:name, :start, :duration, :cutoff, keyword_init: true)
  Row = Struct.new(:batch, :outcome, :detail, keyword_init: true)

  BATCHES = [
    Batch.new(name: "Same-day ACH origination", start: 930, duration: 40, cutoff: 975),
    Batch.new(name: "Settlement file", start: 1020, duration: 25, cutoff: 1080),
    Batch.new(name: "Card capture sweep", start: 1380, duration: 30, cutoff: 1439)
  ].freeze

  MODES = {
    "ec2_restart" => "Today: deploy script restarts the hosts",
    "rollout" => "Kubernetes Deployment rollout",
    "job" => "Kubernetes Job (not touched by a rollout)"
  }.freeze

  GRACE_MIN = 10
  RESTART_MIN = { "ec2_restart" => 12, "rollout" => 3 }.freeze

  def self.clock(min) = format("%02d:%02d", (min / 60) % 24, min % 60)

  def self.parse(text)
    h, m = text.to_s.match(/\A([01]?\d|2[0-3]):([0-5]\d)\z/)&.captures
    h && h.to_i * 60 + m.to_i
  end

  def self.assess(at:, mode:, checkpoint:)
    rows = BATCHES.filter_map { |b| row(b, at, mode, checkpoint) }
    verdict = rows.any? { |r| %i[missed_cutoff duplicate_risk].include?(r.outcome) } ? :block : :allow
    { verdict:, rows:, next_safe: verdict == :block ? next_safe(at, mode, checkpoint) : nil }
  end

  def self.next_safe(at, mode, checkpoint)
    (at + 1..at + 1440).find { |t| assess_rows(t % 1440, mode, checkpoint).none? { |r| %i[missed_cutoff duplicate_risk].include?(r.outcome) } }&.%(1440)
  end

  def self.assess_rows(at, mode, checkpoint) = BATCHES.filter_map { |b| row(b, at, mode, checkpoint) }

  def self.row(batch, at, mode, checkpoint)
    finish = batch.start + batch.duration
    return unless at >= batch.start && at < finish

    remaining = finish - at
    return Row.new(batch:, outcome: :untouched, detail: "Runs in its own Job pod; finishes #{clock(finish)}.") if mode == "job"

    grace = mode == "rollout" ? GRACE_MIN : 0
    return Row.new(batch:, outcome: :drains, detail: "#{remaining} min left fits in the #{grace} min grace period.") if remaining <= grace

    left = checkpoint ? remaining - grace : batch.duration
    done = at + grace + RESTART_MIN.fetch(mode) + left
    killed = "Killed at #{clock(at + grace)}"
    return Row.new(batch:, outcome: :duplicate_risk, detail: "#{killed} with no idempotency key: the rerun can submit payments twice.") unless checkpoint
    return Row.new(batch:, outcome: :missed_cutoff, detail: "#{killed}, resumes, finishes #{clock(done)}, after the #{clock(batch.cutoff)} cutoff.") if done > batch.cutoff

    Row.new(batch:, outcome: :resumes, detail: "#{killed}, resumes from checkpoint, finishes #{clock(done)}, before #{clock(batch.cutoff)}.")
  end
end
