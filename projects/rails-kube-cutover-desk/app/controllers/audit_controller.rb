class AuditController < ApplicationController
  def index
    @events = OpsEvent.order(id: :desc).limit(40)
  end
end
