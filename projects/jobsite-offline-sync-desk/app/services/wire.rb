# Response and request shapes per API version. v1 is frozen: shipped apps cannot be updated on demand.
module Wire
  V1_STATUS = { "open" => "open", "in_progress" => "in_progress", "blocked" => "open", "done" => "done" }.freeze
  V1_WRITABLE = %w[title status assignee].freeze

  def self.task(task, version)
    base = { "id" => task.uid, "sheet" => task.sheet, "title" => task.title, "assignee" => task.assignee,
             "deleted" => task.deleted, "seq" => task.seq }
    return base.merge("status" => V1_STATUS.fetch(task.status)) if version == "v1"

    base.merge("status" => task.status, "priority" => task.priority, "note" => task.note)
  end

  # A v1 app never sees priority or note, so it must not be able to blank them by omission.
  def self.writable(fields, version)
    fields.slice(*(version == "v1" ? V1_WRITABLE : Task::EDITABLE))
  end
end
