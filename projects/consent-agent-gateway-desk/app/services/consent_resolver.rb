# Same rules the browser SDK applies; the publish gate runs them against a candidate config.
module ConsentResolver
  Result = Struct.new(:analytics, :advertising, :reason, keyword_init: true)

  def self.resolve(config, region:, gpc:, stored: nil)
    rule = config.dig("regions", region) || config.dig("regions", "other")
    default = rule["mode"] != "opt_in"
    analytics = stored ? stored["analytics"] : default
    advertising = stored ? stored["advertising"] : default
    reason = stored ? "stored choice" : "#{rule['mode']} default"
    if gpc && rule["honor_gpc"]
      advertising = false
      reason += ", GPC opts out of advertising"
    elsif gpc
      reason += ", GPC ignored (honor_gpc is off)"
    end
    Result.new(analytics: analytics, advertising: advertising, reason: reason)
  end
end
