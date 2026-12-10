# Field-level three-way merge: a field is contested only if someone else changed it after the device's last sync.
module Merge
  Result = Struct.new(:outcome, :apply, :conflicts, :detail, keyword_init: true)

  def self.decide(current:, field_seqs:, base_seq:, changes:, deleted: false)
    if deleted
      return Result.new(outcome: "conflict", apply: {}, conflicts: changes.keys,
                        detail: "task was deleted after this device last synced; edit held, task stays deleted")
    end

    apply = {}
    conflicts = []
    changes.each do |field, value|
      next if current[field] == value

      field_seqs[field].to_i > base_seq ? conflicts << field : apply[field] = value
    end
    others = field_seqs.any? { |f, s| s.to_i > base_seq && !changes.key?(f) }
    Result.new(outcome: outcome_for(apply, conflicts, others), apply: apply, conflicts: conflicts,
               detail: detail_for(apply, conflicts, others))
  end

  def self.outcome_for(apply, conflicts, others)
    return "conflict" if conflicts.any?
    return "noop" if apply.empty?

    others ? "merged" : "applied"
  end

  def self.detail_for(apply, conflicts, others)
    parts = []
    parts << "wrote #{apply.keys.join(', ')}" if apply.any?
    parts << "kept someone else's newer change to other fields" if others && apply.any?
    parts << "held #{conflicts.join(', ')} for a person: changed in the cloud after this device last synced" if conflicts.any?
    parts.empty? ? "cloud already had these values" : parts.join("; ")
  end
end
