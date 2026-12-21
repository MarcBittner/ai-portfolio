module Seed
  TENANT = "acme-shop".freeze
  OTHER_TENANT = "globex".freeze

  CONFIG = {
    "banner" => { "title" => "Your privacy choices", "text" => "We use cookies to run the shop and, with your consent, to measure and advertise." },
    "regions" => {
      "EU" => { "mode" => "opt_in", "honor_gpc" => true },
      "US-CA" => { "mode" => "opt_out", "honor_gpc" => true },
      "US-other" => { "mode" => "opt_out", "honor_gpc" => true },
      "other" => { "mode" => "notice", "honor_gpc" => true }
    }
  }.freeze

  SUBJECTS = [
    ["sub_1042", "ana.ruiz@example.com", "EU", true, false],
    ["sub_1043", "joe.park@example.com", "US-CA", true, true],
    ["sub_1044", "li.wei@example.com", "US-other", false, false],
    ["sub_1045", "maria.rossi@example.com", "EU", false, false]
  ].freeze

  def self.run
    [TENANT, OTHER_TENANT].each do |t|
      ConfigVersion.create!(tenant: t, number: 1, status: "published", body: CONFIG.to_json, note: "initial", author: "seed")
    end
    SUBJECTS.each do |ref, email, region, an, ad|
      Subject.create!(tenant: TENANT, ref: ref, email: email, region: region, analytics: an, advertising: ad)
    end
  end

  def self.reset!
    ConfigVersion.delete_all
    Subject.delete_all
    run
  end
end
