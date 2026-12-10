# Would a proposed v1 response break an app already installed on a phone?
module Contract
  V1 = { "id" => "string", "sheet" => "string", "title" => "string", "assignee" => "string",
         "deleted" => "boolean", "seq" => "integer", "status" => "string" }.freeze
  ENUMS = { "status" => %w[open in_progress done] }.freeze

  SAMPLE = { "id" => "T-102", "sheet" => "E-201", "title" => "Rough-in outlets", "assignee" => "Dev",
             "deleted" => false, "seq" => 7, "status" => "open" }.freeze

  PROPOSALS = {
    "add_priority" => ["Add a priority field", SAMPLE.merge("priority" => "high")],
    "rename_assignee" => ["Rename assignee to assignee_id", SAMPLE.except("assignee").merge("assignee_id" => 41)],
    "send_blocked" => ["Send the new blocked status to old apps", SAMPLE.merge("status" => "blocked")],
    "seq_as_string" => ["Send seq as a string", SAMPLE.merge("seq" => "7")]
  }.freeze

  def self.type_of(value)
    case value
    when true, false then "boolean"
    when Integer then "integer"
    when String then "string"
    when nil then "null"
    else value.class.name.downcase
    end
  end

  def self.check(response)
    breaks = V1.filter_map do |field, type|
      if !response.key?(field) then "#{field} was removed; old apps read it"
      elsif type_of(response[field]) != type then "#{field} changed from #{type} to #{type_of(response[field])}"
      elsif ENUMS[field] && !ENUMS[field].include?(response[field])
        "#{field} can now be #{response[field].inspect}; old apps only know #{ENUMS[field].join(', ')}"
      end
    end
    { "compatible" => breaks.empty?, "breaks" => breaks, "added" => response.keys - V1.keys }
  end
end
