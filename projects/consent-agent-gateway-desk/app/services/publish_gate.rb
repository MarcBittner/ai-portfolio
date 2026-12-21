module PublishGate
  def self.problems(config)
    out = []
    out << "banner text is empty" if config.dig("banner", "text").to_s.strip.empty?
    config["regions"].each do |region, rule|
      unless %w[opt_in opt_out notice].include?(rule["mode"])
        out << "#{region}: unknown mode #{rule['mode'].inspect}"
        next
      end
      loud = ConsentResolver.resolve(config, region: region, gpc: true, stored: { "analytics" => true, "advertising" => true })
      out << "#{region}: a visitor sending GPC would still be tracked for advertising" if loud.advertising
      first = ConsentResolver.resolve(config, region: region, gpc: false)
      out << "#{region}: opt-in region defaults to advertising on" if rule["mode"] == "opt_in" && first.advertising
    end
    out
  end
end
