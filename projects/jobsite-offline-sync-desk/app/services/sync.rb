module Sync
  PAGE = 500
  Invalid = Class.new(StandardError)

  def self.push(op, device:, version:)
    op_id = op["op_id"].to_s
    raise Invalid, "op_id is required" if op_id.empty? || op_id.length > 80

    Change.transaction do
      # The unique op_id makes a retry after a lost acknowledgement a no-op.
      prior = Change.find_by(op_id: op_id)
      next { "op_id" => op_id, "outcome" => "duplicate", "change" => prior.id, "detail" => "already received; not applied twice" } if prior

      task = Task.find_by(uid: op["task_id"].to_s) or raise Invalid, "unknown task_id"
      fields = Wire.writable(op["fields"].to_h.transform_values { |v| v.to_s.first(200) }, version)
      raise Invalid, "no writable fields" if fields.empty?
      raise Invalid, "unknown status" if fields["status"] && !Task::STATUSES.include?(fields["status"])

      record(op_id, task, fields, op["base_seq"].to_i, device, version)
    end
  end

  def self.record(op_id, task, fields, base_seq, device, version)
    result = Merge.decide(current: task.attributes, field_seqs: task.field_seqs, base_seq: base_seq,
                          changes: fields, deleted: task.deleted)
    change = Change.create!(op_id: op_id, task_uid: task.uid, device: device, api_version: version, base_seq: base_seq,
                            fields: fields, outcome: result.outcome, detail: result.detail)
    result.conflicts.each do |f|
      change.conflicts.create!(task_uid: task.uid, field: f, server_value: task[f], device_value: fields[f])
    end
    write(task, result.apply) if result.apply.any?
    { "op_id" => op_id, "outcome" => result.outcome, "change" => change.id, "detail" => result.detail }
  end

  def self.write(task, values)
    seq = Task.next_seq
    task.update!(values.merge(seq: seq, field_seqs: task.field_seqs.merge(values.keys.index_with(seq))))
  end

  def self.pull(cursor, version:, limit: PAGE)
    limit = limit.to_i.clamp(1, PAGE)
    rows = Task.where("seq > ?", cursor.to_i).order(:seq).limit(limit + 1).to_a
    page = rows.first(limit)
    { "tasks" => page.map { |t| Wire.task(t, version) }, "cursor" => page.last&.seq || cursor.to_i, "has_more" => rows.size > limit }
  end
end
