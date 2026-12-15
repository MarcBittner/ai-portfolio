module HotwireNative
  module PathConfig
    RULES = [
      { patterns: [".*"], properties: { context: "default", pull_to_refresh_enabled: true } },
      { patterns: ["/enrollments/\\d+$"], properties: { context: "modal", pull_to_refresh_enabled: false } },
      { patterns: ["/cohorts/\\d+$"], properties: { context: "default", pull_to_refresh_enabled: true } },
      { patterns: ["/audit$"], properties: { presentation: "replace" } },
      { patterns: ["/attendance$"], properties: { view_controller: "attendance_roster", pull_to_refresh_enabled: false } },
      { patterns: ["/configurations/.*"], properties: { context: "modal" } }
    ].freeze

    SAMPLES = [
      ["/", "Enrollment review"],
      ["/enrollments/11", "Application detail"],
      ["/cohorts/1", "Explorers class and waitlist"],
      ["/attendance", "Attendance"],
      ["/billing", "Family billing"],
      ["/audit", "Audit trail"],
      ["/configurations/ios_v1", "This page"]
    ].freeze

    BRIDGE_COMPONENTS = [
      { name: "form", purpose: "Move the Waitlist, Approve and Save buttons into the native navigation bar." },
      { name: "nav-button", purpose: "Show a native button for Mark as sent on a family notice." },
      { name: "menu", purpose: "Offer Present, Late and Absent as a native sheet on the attendance roster." }
    ].freeze

    module_function

    def document = { settings: {}, rules: RULES }

    def properties_for(path)
      RULES.select { |r| r[:patterns].any? { |p| path.match?(Regexp.new(p)) } }.map { |r| r[:properties] }.reduce({}, :merge)
    end

    def screens
      SAMPLES.map do |path, title|
        props = properties_for(path)
        { path: path, title: title, kind: props[:view_controller] ? "native screen" : "web view", properties: props }
      end
    end
  end
end
