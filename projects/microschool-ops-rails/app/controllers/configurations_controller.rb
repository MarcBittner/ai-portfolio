class ConfigurationsController < ApplicationController
  def ios
    render json: {
      settings: {},
      rules: [
        { patterns: [".*"], properties: { context: "default", pull_to_refresh_enabled: true } },
        { patterns: ["/enrollments/\\d+$"], properties: { context: "modal", pull_to_refresh_enabled: false } },
        { patterns: ["/audit$"], properties: { presentation: "replace" } }
      ]
    }
  end
end
