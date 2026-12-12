require "digest"

class AuditEvent < ApplicationRecord
  GENESIS = ("0" * 64).freeze

  def self.record(subject:, actor:, action:, detail: "")
    transaction do
      connection.execute("SELECT pg_advisory_xact_lock(7001)")
      prev = order(:id).last&.digest || GENESIS
      create!(subject: subject, actor: actor, action: action, detail: detail,
              prev_digest: prev, digest: digest_for(prev, subject, actor, action, detail))
    end
  end

  def self.digest_for(prev, *parts)
    Digest::SHA256.hexdigest([prev, *parts].join("|"))
  end

  def self.intact?
    prev = GENESIS
    order(:id).all? do |e|
      ok = e.prev_digest == prev && e.digest == digest_for(prev, e.subject, e.actor, e.action, e.detail)
      prev = e.digest
      ok
    end
  end
end
