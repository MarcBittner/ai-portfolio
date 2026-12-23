class DeskController < ApplicationController
  DEFAULT_HOUR = 14
  VIEWER = /\A[\w-]{1,40}\z/

  def show
    @hour = hour
    @campaigns = Campaign.includes(:spend_total).order(:id).to_a
    @live = Counters.spend(@campaigns.map(&:id))
    @pending = pending
    @results = session[:results] || {}
  end

  def health
    ApplicationRecord.connection.select_value("SELECT 1")
    REDIS.ping
    render json: { status: "ok", campaigns: Campaign.count }
  end

  def ad_request
    viewer = params[:viewer].to_s.strip
    return back("request", "error" => "Viewer id: letters, numbers, - and _ only, up to 40.") unless viewer.match?(VIEWER)

    d = AdServer.decide(viewer:, hour:)
    session[:offer] = d.campaign && { "campaign_id" => d.campaign.id, "viewer" => viewer, "event_id" => d.event_id }
    back("request",
      "viewer" => viewer, "served" => d.campaign && "#{d.campaign.advertiser}: #{d.campaign.name}", "event_id" => d.event_id,
      "skipped" => d.skipped.map { |c, why| "#{c.name}: #{AdServer::REASONS.fetch(why)}" })
  end

  def impression
    offer = session[:offer]
    campaign = offer && Campaign.find_by(id: offer["campaign_id"])
    return back("impression", "error" => "Request an ad first.") unless campaign

    attempts = Array.new(2) do
      AdServer.record_impression(campaign:, viewer: offer["viewer"], event_id: offer["event_id"])
    end
    back("impression", "campaign" => campaign.name, "billed" => attempts.count(true), "sent" => attempts.size)
  end

  def burst
    mode = params[:mode] == "atomic" ? "atomic" : "naive"
    r = Burst.run(mode:)
    previous = session.dig(:results, "burst") || {}
    back("burst", previous.merge(mode => { "served" => r.served, "room" => r.room, "requests" => r.requests, "over" => r.over_micros }))
  end

  def rollup
    before = pending
    job = RollupJob.perform_later
    40.times do
      break if pending.zero?

      sleep 0.1
    end
    back("rollup", "job" => job.job_id, "picked" => before, "left" => pending)
  end

  def clear_cache
    Counters.clear
    back("cache", "text" => "Redis counters cleared. Redis now reads $0.00 although impressions were billed: ad requests would overspend until the counters are rebuilt.")
  end

  def rebuild_cache
    Counters.rebuild
    back("cache", "text" => "Counters rebuilt from the impressions stored in Postgres.")
  end

  def update_campaign
    campaign = Campaign.find(params[:id])
    dollars = Float(params[:daily_budget], exception: false)
    ok = dollars&.finite? && campaign.update(daily_budget_micros: (dollars.clamp(-1, 1_000_000) * 1_000_000).round,
      frequency_cap: params[:frequency_cap], paused: params[:paused] == "1")
    back("campaign", "text" => ok ? "Saved #{campaign.name}." : "Not saved: budget $0 to $100,000, cap 1 to 100.")
  end

  def reset
    SampleData.load
    session.delete(:results)
    session.delete(:offer)
    redirect_to root_path
  end

  private

  # Polled while another process writes, so the per-request query cache must be skipped.
  def pending = Impression.uncached { Impression.where(rolled_up: false).count }

  def hour
    (params[:hour].presence || session[:hour] || DEFAULT_HOUR).to_i.clamp(0, 23).tap { |h| session[:hour] = h }
  end

  # Results live in the cookie session, so shared visitors never see each other's messages.
  def back(section, data)
    results = (session[:results] || {}).slice("request", "burst")
    session[:results] = results.merge(section => data)
    redirect_to root_path(anchor: section)
  end
end
