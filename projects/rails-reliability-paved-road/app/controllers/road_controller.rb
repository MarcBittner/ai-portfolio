class RoadController < ApplicationController
  OBJECTIVES = [99.0, 99.5, 99.9, 99.95].freeze
  THRESHOLDS = [0.5, 1.0, 2.0, 5.0].freeze

  def index
    @findings = PavedRoad::Opportunities.all
    @team = PavedRoad::Catalog.teams.include?(params[:team]) ? params[:team] : nil
    @services = PavedRoad::Catalog::SERVICES.select { |s| @team.nil? || s.team == @team }
    @findings = @findings.select { |f| @team.nil? || f.service.team == @team }
  end

  def service
    @service = PavedRoad::Catalog.find(params[:id]) or return head(:not_found)
    @objective = pick(OBJECTIVES, params[:objective], @service.target)
    @threshold = pick(THRESHOLDS, params[:threshold], 1.0)
    series = PavedRoad::Telemetry.for(@service)
    @status = PavedRoad::Slo.status(series, @objective)
    @page = PavedRoad::Alerts.burn_rate(series, @objective, PavedRoad::Alerts::PAGE)
    @ticket = PavedRoad::Alerts.burn_rate(series, @objective, PavedRoad::Alerts::TICKET)
    @static = PavedRoad::Alerts.static_threshold(series, @threshold)
    @daily = series.errors.each_slice(PavedRoad::Telemetry::BUCKETS_PER_DAY)
                   .zip(series.requests.each_slice(PavedRoad::Telemetry::BUCKETS_PER_DAY))
                   .map { |e, r| e.sum * 100.0 / r.sum }
    @findings = PavedRoad::Opportunities.all([@service])
    @p95 = PavedRoad::Telemetry.weekly_p95(@service)
  end

  def standard
    @adoption = PavedRoad::Standard.adoption
  end

  def rules
    service = PavedRoad::Catalog.find(params[:id]) or return head(:not_found)
    objective = pick(OBJECTIVES, params[:objective], service.target)
    send_data PavedRoad::Rules.for(service, objective), filename: "#{service.id}-alerts.yml", type: "text/yaml"
  end

  def metrics
    render plain: PavedRoad.registry.render
  end

  private

  def pick(allowed, value, fallback)
    allowed.find { |a| a.to_s == value.to_s } || fallback
  end
end
