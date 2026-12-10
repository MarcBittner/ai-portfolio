# Synthetic jobsite, three clients and the scripted walkthrough.
module Jobsite
  TASKS = [
    ["T-101", "A-201", "Hang drywall, corridor 2 east", "in_progress", "Rosa (drywall)", "normal", ""],
    ["T-102", "E-201", "Rough-in outlets, rooms 210-214", "open", "Dev (electrical)", "high", "Inspector booked Friday"],
    ["T-103", "P-201", "Pressure test domestic water, level 2", "open", "Sam (plumbing)", "high", ""],
    ["T-104", "A-201", "Replace cracked door frame, room 207", "open", "Rosa (drywall)", "low", ""],
    ["T-105", "M-201", "Set rooftop unit curb flashing", "open", "Lee (mechanical)", "normal", ""]
  ].freeze

  DEVICES = [
    ["office", "Office web", "v2"],
    ["foreman", "Foreman tablet", "v2"],
    ["electrician", "Electrician phone (old app)", "v1"]
  ].freeze

  def self.seed!
    ApplicationRecord.transaction do
      [Conflict, Change, Task, Device, Event].each(&:delete_all)
      TASKS.each_with_index do |(uid, sheet, title, status, assignee, priority, note), i|
        seq = i + 1
        Task.create!(uid: uid, sheet: sheet, title: title, status: status, assignee: assignee, priority: priority,
                     note: note, seq: seq, field_seqs: Task::EDITABLE.index_with(seq))
      end
      DEVICES.each { |key, name, v| Device.create!(key: key, name: name, api_version: v, cursor: TASKS.size) }
      Event.log("Level 2 loaded: 5 tasks. All three clients are synced.")
    end
  end

  # Both field devices drop off the network, the office keeps working, the crew keeps editing.
  def self.go_offline!
    seed!
    Device.where(key: %w[foreman electrician]).update_all(online: false)
    Event.log("Level 2 slab blocks the signal: foreman tablet and electrician phone are offline.")
    base = TASKS.size
    office = Sync.push({ "op_id" => "office-1", "task_id" => "T-102", "base_seq" => base,
                         "fields" => { "status" => "blocked", "note" => "Panel drawing revised: hold rough-in" } },
                       device: "office", version: "v2")
    Event.log("Office marks T-102 blocked and adds a note (change ##{office['change']}).")
    queue!("foreman", "T-101", "status" => "done")
    queue!("foreman", "T-102", "assignee" => "Priya (electrical)")
    queue!("electrician", "T-102", "status" => "done")
    queue!("electrician", "T-103", "title" => "Pressure test domestic water, level 2 (passed 80 psi)")
  end

  def self.queue!(key, uid, fields)
    d = Device.find_by!(key: key)
    op = { "op_id" => "#{key}-#{d.outbox.size + 1}", "task_id" => uid, "base_seq" => d.cursor, "fields" => fields }
    d.update!(outbox: d.outbox + [op])
    Event.log("#{d.name} saves offline: #{uid} #{fields.map { |k, v| "#{k} = #{v}" }.join(', ')}")
  end

  # The first send reaches the server but the acknowledgement is lost, so the client sends everything again.
  def self.reconnect!(key)
    d = Device.find_by!(key: key)
    return Event.log("#{d.name} has nothing waiting. Press step 1 first.") if d.outbox.empty?

    first = d.outbox.map { |op| Sync.push(op, device: key, version: d.api_version) }
    first.each { |r| Event.log("#{d.name} reconnects, change ##{r['change']}: #{r['outcome']} (#{r['detail']}).") }
    retried = d.outbox.map { |op| Sync.push(op, device: key, version: d.api_version) }
    Event.log("Signal drops before the reply arrives; #{d.name} resends #{retried.size} edits: " \
              "#{retried.count { |r| r['outcome'] == 'duplicate' }} recognised as duplicates, none applied twice.")
    d.update!(outbox: [], online: true, cursor: Task.maximum(:seq))
  end

  def self.resolve!(id, choice)
    c = Conflict.unresolved.find(id)
    Conflict.transaction do
      task = Task.find_by!(uid: c.task_uid)
      Sync.write(task, { c.field => c.device_value }) if choice == "device" && !task.deleted
      c.update!(resolution: choice == "device" ? "device" : "server")
    end
    Event.log("A person resolved #{c.task_uid} #{c.field}: kept the #{c.resolution == 'device' ? 'field' : 'office'} value.")
  end
end
