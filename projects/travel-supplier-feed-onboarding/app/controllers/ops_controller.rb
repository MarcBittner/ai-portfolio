class OpsController < ApplicationController
  def index
    @events = OpsEvent.order(id: :desc).limit(30)
    @imports = Import.where(state: "imported").count
    @bookings = Booking.count
    @rejects = ImportReject.group(:reason).count.transform_keys { |r| r.gsub(/[\d.,]+/, "#") }.each_with_object(Hash.new(0)) { |(k, v), h| h[k] += v }
    @errors = OpsEvent.where(kind: %w[import_error gateway_error]).count
  end
end
