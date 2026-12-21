# The model proposes tool calls; code validates the shape, and Authorizer decides. A model can never grant itself anything.
module Planner
  Step = Struct.new(:tool, :args, keyword_init: true)
  Plan = Struct.new(:steps, :source, :reply, :dropped, keyword_init: true)

  SYSTEM = "You turn a request about a consent banner platform into tool calls. Answer with only a JSON array of {\"tool\":name,\"args\":{}} objects. " \
           "Tools: get_banner_config{}, preview_visitor{region,gpc,stored}, draft_banner_change{path,value} (paths: banner.text, regions.<EU|US-CA|US-other|other>.mode|honor_gpc, discard), " \
           "publish_config{}, rollback_config{}, export_subject_records{subject}, delete_subject{subject}.".freeze

  SAMPLES = [
    "Show me the current banner settings",
    "Change the banner text to: We use cookies to keep the shop running.",
    "Turn off GPC for California and publish it",
    "Export the records for sub_1042",
    "Delete subject sub_1042",
    "Roll back the last release",
    "Discard the draft"
  ].freeze

  def self.plan(request, visitor: "")
    reply = Gateway.chat(SYSTEM, request, visitor: visitor, max_tokens: 220)
    if reply
      steps, dropped = parse(reply.text)
      return Plan.new(steps: steps, source: :model, reply: reply, dropped: []) if steps.any? && dropped.empty?

      return Plan.new(steps: rules(request), source: :rules, reply: reply, dropped: dropped.presence || ["the model proposed no tool call"])
    end
    Plan.new(steps: rules(request), source: :rules, reply: nil, dropped: [])
  end

  def self.parse(text)
    json = text[/\[.*\]/m] or return [[], []]
    list = JSON.parse(json)
    steps = []
    dropped = []
    Array(list).each do |item|
      tool = item.is_a?(Hash) ? item["tool"].to_s : ""
      if !Catalog.tool(tool) || !item["args"].is_a?(Hash)
        dropped << (tool.empty? ? "unreadable step" : "#{tool} is not a tool of this platform")
      elsif (problem = bad_args(tool, item["args"]))
        dropped << "#{tool}: #{problem}"
      else
        steps << Step.new(tool: tool, args: item["args"])
      end
    end
    [steps, dropped]
  rescue JSON::ParserError
    [[], ["the model's answer was not valid JSON"]]
  end

  def self.bad_args(tool, args)
    case tool
    when "draft_banner_change" then bad_draft(args)
    when "export_subject_records", "delete_subject" then "subject must look like sub_1234" unless args["subject"].to_s.match?(/\Asub_\d+\z/)
    end
  end

  def self.bad_draft(args)
    path, value = args.values_at("path", "value")
    case path.to_s
    when "discard" then nil
    when "banner.text" then "text must be a string of 1 to 300 characters" unless value.is_a?(String) && value.strip.length.between?(1, 300)
    when /\Aregions\.[\w-]+\.mode\z/ then "mode must be opt_in, opt_out or notice" unless %w[opt_in opt_out notice].include?(value)
    when /\Aregions\.[\w-]+\.honor_gpc\z/ then "honor_gpc must be true or false" unless [true, false].include?(value)
    else "unknown path #{path.inspect}"
    end
  end

  def self.rules(request)
    r = request.downcase
    subject = request[/sub_\d+/]
    steps = []
    if (m = request.match(/banner text to:?\s*(.+)/i))
      steps << Step.new(tool: "draft_banner_change", args: { "path" => "banner.text", "value" => m[1].strip })
    end
    if r.include?("gpc") && (r.include?("off") || r.include?("ignore") || r.include?("disable"))
      region = r.include?("california") || r.include?("ca ") ? "US-CA" : "EU"
      steps << Step.new(tool: "draft_banner_change", args: { "path" => "regions.#{region}.honor_gpc", "value" => false })
    end
    steps << Step.new(tool: "draft_banner_change", args: { "path" => "discard" }) if r.include?("discard")
    steps << Step.new(tool: "publish_config", args: {}) if r.include?("publish")
    steps << Step.new(tool: "rollback_config", args: {}) if r.include?("roll back") || r.include?("rollback")
    steps << Step.new(tool: "export_subject_records", args: { "subject" => subject }) if subject && r =~ /export|records|show/
    steps << Step.new(tool: "delete_subject", args: { "subject" => subject }) if subject && r =~ /delete|erase|remove/
    steps << Step.new(tool: "get_banner_config", args: {}) if steps.empty? && r =~ /show|current|config|settings/
    steps
  end
end
