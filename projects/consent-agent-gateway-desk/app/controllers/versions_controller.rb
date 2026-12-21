class VersionsController < ApplicationController
  def show
    t = Seed::TENANT
    @versions = ConfigVersion.where(tenant: t).order(number: :desc)
    @published = ConfigVersion.published(t)
    @draft = ConfigVersion.draft(t)
    @region = params[:region].presence || "US-CA"
    @gpc = params[:gpc] == "1"
    @stored = params[:stored].presence
    stored = { "advertising" => true, "analytics" => true } if @stored == "accepted"
    resolve = ->(v) { v && ConsentResolver.resolve(v.config, region: @region, gpc: @gpc, stored: stored) }
    @live = resolve.(@published)
    @candidate = resolve.(@draft)
    @problems = @draft ? PublishGate.problems(@draft.config) : []
  end

  def rollback
    outcome = Executor.call(Catalog.agent("release-agent"), "rollback_config", {})
    flash_note = outcome.ok? ? outcome.result[:note] : (outcome.error || outcome.decision.reason)
    redirect_to versions_path(note: flash_note)
  end
end
