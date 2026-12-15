class ConfigurationsController < ApplicationController
  def ios
    respond_to do |format|
      format.json { render json: HotwireNative::PathConfig.document }
      format.html do
        @screens = HotwireNative::PathConfig.screens
        @document = JSON.pretty_generate(HotwireNative::PathConfig.document)
        @bridge = HotwireNative::PathConfig::BRIDGE_COMPONENTS
      end
    end
  end
end
