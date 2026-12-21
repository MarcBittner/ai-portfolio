module Executor
  Outcome = Struct.new(:decision, :result, :error, :redactions, keyword_init: true) do
    def ok? = decision.allowed && error.nil?
  end

  def self.call(agent, tool_name, args, approved: false)
    args = (args || {}).to_h.transform_keys(&:to_s)
    tool = Catalog.tool(tool_name)
    decision = Authorizer.decide(agent, tool, args, approved: approved)
    outcome = Outcome.new(decision: decision, redactions: 0)
    if decision.allowed
      begin
        outcome.result = run(agent, tool, args, outcome)
      rescue ArgumentError => e
        outcome.error = e.message
      end
    end
    OpsEvent.record("tool_call", "#{tool_name} #{summary(outcome)}", agent: agent.name)
    outcome
  end

  def self.summary(o) = o.ok? ? "allowed" : "denied (#{o.decision.reason || o.error})"

  def self.run(agent, tool, args, outcome)
    t = agent.tenant
    case tool.name
    when "get_banner_config" then ConfigVersion.published(t).then { |v| { version: v.number, config: v.config } }
    when "preview_visitor" then preview(t, args)
    when "draft_banner_change" then draft(agent, t, args)
    when "publish_config" then publish(agent, t)
    when "rollback_config" then rollback(agent, t)
    when "export_subject_records" then export(agent, t, args, outcome)
    when "delete_subject" then erase(t, args)
    end
  end

  def self.preview(tenant, args)
    stored = args["stored"].is_a?(Hash) ? args["stored"] : nil
    r = ConsentResolver.resolve(ConfigVersion.published(tenant).config, region: args["region"].to_s, gpc: args["gpc"] == true, stored: stored)
    { analytics: r.analytics, advertising: r.advertising, reason: r.reason }
  end

  PATHS = %r{\A(banner\.text|regions\.(EU|US-CA|US-other|other)\.(mode|honor_gpc))\z}

  def self.draft(agent, tenant, args)
    path = args["path"].to_s
    if path == "discard"
      ConfigVersion.where(tenant: tenant, status: "draft").delete_all
      return { discarded: true }
    end
    raise ArgumentError, "path must be banner.text or regions.<region>.mode|honor_gpc" unless PATHS.match?(path)

    problem = Planner.bad_draft(args) and raise ArgumentError, problem
    base = (ConfigVersion.draft(tenant) || ConfigVersion.published(tenant))
    config = base.config
    keys = path.split(".")
    holder = keys[0..-2].inject(config) { |h, k| h[k] }
    holder[keys.last] = args["value"]
    ConfigVersion.where(tenant: tenant, status: "draft").delete_all
    v = ConfigVersion.create!(tenant: tenant, number: ConfigVersion.next_number(tenant), status: "draft", body: config.to_json,
                              note: "#{path} = #{args['value'].inspect}", author: agent.name)
    { draft: v.number, change: v.note }
  end

  def self.publish(agent, tenant)
    d = ConfigVersion.draft(tenant) or raise ArgumentError, "there is no draft to publish"
    problems = PublishGate.problems(d.config)
    raise ArgumentError, "policy gate blocked the publish: #{problems.join('; ')}" if problems.any?

    ConfigVersion.where(tenant: tenant, status: "published").update_all(status: "superseded")
    d.update!(status: "published", author: agent.name)
    { published: d.number, note: d.note }
  end

  def self.rollback(agent, tenant)
    current = ConfigVersion.published(tenant)
    previous = ConfigVersion.where(tenant: tenant, status: "superseded").order(number: :desc).first or raise ArgumentError, "nothing to roll back to"
    current.update!(status: "superseded")
    v = ConfigVersion.create!(tenant: tenant, number: ConfigVersion.next_number(tenant), status: "published", body: previous.body,
                              note: "rollback to v#{previous.number}", author: agent.name)
    { published: v.number, note: v.note }
  end

  def self.export(agent, tenant, args, outcome)
    s = Subject.find_by(tenant: tenant, ref: args["subject"].to_s, deleted: false) or raise ArgumentError, "no such subject"
    see = agent.scopes.include?("pii:view")
    outcome.redactions = see ? 0 : 1
    { subject: s.ref, email: see ? s.email : mask(s.email), region: s.region, analytics: s.analytics, advertising: s.advertising }
  end

  def self.erase(tenant, args)
    s = Subject.find_by(tenant: tenant, ref: args["subject"].to_s, deleted: false) or raise ArgumentError, "no such subject"
    s.update!(deleted: true, email: "erased")
    { erased: s.ref }
  end

  def self.mask(email) = email.sub(/\A(.)[^@]*/) { "#{$1}***" }
end
