# Every agent call, from the MCP endpoint or the planner, passes these checks in this order.
module Authorizer
  RATE_LIMIT = 8
  Check = Struct.new(:name, :ok, :detail, keyword_init: true)
  Decision = Struct.new(:allowed, :checks, keyword_init: true) do
    def reason = checks.find { |c| !c.ok }&.then { |c| "#{c.name}: #{c.detail}" }
  end

  def self.decide(agent, tool, args, approved: false)
    checks = []
    add = ->(name, ok, detail) { checks << Check.new(name: name, ok: ok, detail: detail) && ok }
    return Decision.new(allowed: false, checks: [Check.new(name: "tool exists", ok: false, detail: "no such tool")]) unless tool

    add.("tool exists", true, tool.name) &&
      add.("scope", agent.scopes.include?(tool.scope), agent.scopes.include?(tool.scope) ? "token has #{tool.scope}" : "token lacks #{tool.scope}") &&
      add.("tenant", tenant_ok?(agent, args), tenant_detail(agent, args)) &&
      add.("human approval", !tool.destructive || approved, tool.destructive ? (approved ? "approval ticket present" : "destructive tool, no approval ticket") : "not destructive") &&
      add.("rate limit", !limited?(agent), limited?(agent) ? "over #{RATE_LIMIT} calls a minute" : "under #{RATE_LIMIT} calls a minute")
    Decision.new(allowed: checks.all?(&:ok), checks: checks)
  end

  def self.tenant_ok?(agent, args) = args["tenant"].to_s.empty? || args["tenant"] == agent.tenant
  def self.tenant_detail(agent, args) = tenant_ok?(agent, args) ? "acting on #{agent.tenant}" : "asked for #{args['tenant']}, token is bound to #{agent.tenant}"
  def self.limited?(agent) = OpsEvent.where(kind: "tool_call", agent: agent.name).where("created_at > ?", 1.minute.ago).count >= RATE_LIMIT
end
