class LedgerEntry < ApplicationRecord
  KINDS = %w[tuition payment].freeze
  belongs_to :family
  validates :kind, inclusion: { in: KINDS }

  class KeyReused < StandardError; end

  def self.post!(family:, kind:, amount_cents:, memo:, key:)
    existing = find_by(idempotency_key: key)
    return check(existing, family, kind, amount_cents) if existing

    [create!(family: family, kind: kind, amount_cents: amount_cents, memo: memo, idempotency_key: key), false]
  rescue ActiveRecord::RecordNotUnique
    check(find_by!(idempotency_key: key), family, kind, amount_cents)
  end

  def self.check(entry, family, kind, amount_cents)
    same = entry.family_id == family.id && entry.kind == kind && entry.amount_cents == amount_cents
    raise KeyReused, "That payment key was already used for a different amount or family." unless same

    [entry, true]
  end
end
