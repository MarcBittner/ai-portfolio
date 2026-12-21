# Minimal MCP-style JSON-RPC: tools/list and tools/call, bearer token per agent.
class McpController < ActionController::API
  def call
    body = JSON.parse(request.raw_post)
    agent = Catalog.agent_by_token(request.authorization.to_s.delete_prefix("Bearer ").strip)
    return render(json: rpc(body, error: { code: -32001, message: "invalid or missing bearer token" }), status: :unauthorized) unless agent

    case body["method"]
    when "initialize" then render json: rpc(body, result: { protocolVersion: "2025-03-26", serverInfo: { name: "consent-gateway", version: "1" }, capabilities: { tools: {} } })
    when "tools/list" then render json: rpc(body, result: { tools: listed(agent) })
    when "tools/call" then render json: rpc(body, result: invoke(agent, body["params"].to_h))
    else render json: rpc(body, error: { code: -32601, message: "unknown method" })
    end
  rescue JSON::ParserError
    render json: { jsonrpc: "2.0", error: { code: -32700, message: "parse error" } }, status: :bad_request
  end

  private

  def rpc(body, **rest) = { jsonrpc: "2.0", id: body["id"] }.merge(rest)

  def listed(agent)
    Catalog::TOOLS.select { |t| agent.scopes.include?(t.scope) }.map { |t| { name: t.name, description: t.summary, annotations: t.annotations } }
  end

  def invoke(agent, params)
    o = Executor.call(agent, params["name"].to_s, params["arguments"], approved: false)
    text = o.ok? ? o.result.to_json : "denied: #{o.error || o.decision.reason}"
    { content: [{ type: "text", text: text }], isError: !o.ok? }
  end
end
