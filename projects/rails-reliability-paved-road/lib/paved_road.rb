module PavedRoad
end

%w[catalog telemetry slo alerts opportunities standard rules metrics].each { |f| require_relative "paved_road/#{f}" }
