module Catalog
  Tool = Struct.new(:name, :summary, :scope, :read_only, :destructive, :idempotent, :rollback, :returns_pii, keyword_init: true) do
    def annotations = { readOnlyHint: read_only, destructiveHint: destructive, idempotentHint: idempotent }
  end

  Agent = Struct.new(:name, :label, :tenant, :scopes, :token, keyword_init: true)

  TOOLS = [
    Tool.new(name: "get_banner_config", summary: "Read the published consent configuration", scope: "consent:read",
             read_only: true, destructive: false, idempotent: true, rollback: "none needed", returns_pii: false),
    Tool.new(name: "preview_visitor", summary: "What a visitor sees for a region, GPC signal and stored choice", scope: "consent:read",
             read_only: true, destructive: false, idempotent: true, rollback: "none needed", returns_pii: false),
    Tool.new(name: "draft_banner_change", summary: "Stage one change in a draft (path \"discard\" drops it); nothing goes live", scope: "consent:draft",
             read_only: false, destructive: false, idempotent: true, rollback: "discard the draft", returns_pii: false),
    Tool.new(name: "publish_config", summary: "Publish the draft after the policy gate passes", scope: "consent:publish",
             read_only: false, destructive: false, idempotent: false, rollback: "rollback_config", returns_pii: false),
    Tool.new(name: "rollback_config", summary: "Republish the previous version", scope: "consent:publish",
             read_only: false, destructive: false, idempotent: false, rollback: "rollback again", returns_pii: false),
    Tool.new(name: "export_subject_records", summary: "Consent records for one data subject", scope: "consent:subject_export",
             read_only: true, destructive: false, idempotent: true, rollback: "none needed", returns_pii: true),
    Tool.new(name: "delete_subject", summary: "Erase one data subject", scope: "consent:subject_delete",
             read_only: false, destructive: true, idempotent: true, rollback: "none: needs a human approval", returns_pii: false)
  ].freeze

  AGENTS = [
    Agent.new(name: "claude-external", label: "External assistant (Claude, read only)", tenant: Seed::TENANT,
              scopes: %w[consent:read], token: "demo-claude-external"),
    Agent.new(name: "support-agent", label: "Support agent (drafts, exports)", tenant: Seed::TENANT,
              scopes: %w[consent:read consent:draft consent:subject_export], token: "demo-support-agent"),
    Agent.new(name: "release-agent", label: "Release agent (can publish)", tenant: Seed::TENANT,
              scopes: %w[consent:read consent:draft consent:publish], token: "demo-release-agent"),
    Agent.new(name: "privacy-agent", label: "Internal privacy agent (erasure, sees PII)", tenant: Seed::TENANT,
              scopes: %w[consent:read consent:subject_export consent:subject_delete pii:view], token: "demo-privacy-agent"),
    Agent.new(name: "other-tenant-agent", label: "Agent of another customer", tenant: Seed::OTHER_TENANT,
              scopes: %w[consent:read consent:draft consent:publish], token: "demo-other-tenant-agent")
  ].freeze

  def self.tool(name) = TOOLS.find { |t| t.name == name }
  def self.agent(name) = AGENTS.find { |a| a.name == name }
  def self.agent_by_token(token) = AGENTS.find { |a| a.token == token }
end
